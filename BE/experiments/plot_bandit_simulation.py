"""Publication artifacts for the frozen synthetic experiment, not model code."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

import bandit_simulation as sim
import run_bandit_simulation as runner

TITLES = {
    'shared_stationary':'Shared item quality, stationary',
    'feature_stationary':'Feature preferences, stationary',
    'latent_stationary':'Latent preferences, stationary',
    'feature_drift':'Feature preferences, drift at 501',
    'latent_drift':'Latent preferences, drift at 501',
}
LABELS = {'LinUCB_v1':'V1 pooled', 'LinUCB_v2':'V2 current',
          'Reduced18':'Reduced18 (alpha=0)', 'Hybrid18':'Hybrid18 (alpha=0)',
          'Random':'Random', 'Popularity':'Popularity', 'Greedy':'Greedy91'}
COLORS = dict(zip(sim.POLICIES, ['#377eb8','#e41a1c','#4daf4a','#984ea3',
                                '#666666','#ff7f00','#a65628']))
STYLES = dict(zip(sim.POLICIES, ['--','-','-.',':','--','-','-.']))


def read(path):
    with Path(path).open(newline='') as stream:
        return list(csv.DictReader(stream))


def legend(fig):
    handles = [Line2D([0],[0],color=COLORS[name],linestyle=STYLES[name],
                      label=LABELS[name]) for name in sim.POLICIES]
    fig.legend(handles=handles, loc='outside lower center', ncol=4, frameon=False)


def finish(fig, target, name):
    for suffix in ['png','svg']:
        fig.savefig(target/f'{name}.{suffix}', dpi=180, bbox_inches='tight')
    plt.close(fig)


def plot_curves(output, target, metric, ylabel, name):
    rows = read(output/'curve-summary.csv')
    fig, axes = plt.subplots(2,3,figsize=(16,9),layout='constrained')
    for axis, scenario in zip(axes.flat,sim.SCENARIOS):
        for policy in sim.POLICIES:
            selected = sorted([row for row in rows if row['scenario']==scenario and
                               row['policy']==policy and row['metric']==metric],
                              key=lambda row:int(row['interaction']))
            x = [int(row['interaction']) for row in selected]
            axis.plot(x,[float(row['mean']) for row in selected],color=COLORS[policy],
                      linestyle=STYLES[policy],linewidth=1.6)
            axis.fill_between(x,[float(row['ci95_low']) for row in selected],
                              [float(row['ci95_high']) for row in selected],
                              color=COLORS[policy],alpha=.07)
        axis.axvline(251,color='black',alpha=.3,linewidth=.8)
        if scenario.endswith('_drift'):
            axis.axvline(501,color='black',alpha=.5,linestyle=':')
        axis.set(title=TITLES[scenario],xlabel='Total system interactions',ylabel=ylabel)
        axis.grid(alpha=.2)
    axes.flat[-1].axis('off')
    axes.flat[-1].text(.05,.75,'SYNTHETIC ONLY\n30 paired environment seeds\nShading: pointwise 95% t CI across seeds\nNew users: interaction 251\nDrift: interaction 501, initial users only\nNo parameter search / no production changes',
                       transform=axes.flat[-1].transAxes,va='top',fontsize=11,linespacing=1.7)
    fig.suptitle(f'Synthetic contextual bandit — {ylabel.lower()}',fontsize=16)
    legend(fig); finish(fig,target,name)


def plot_local(output,target,cohort):
    rows = read(output/'local-curve-summary.csv')
    scenarios = [s for s in sim.SCENARIOS if s.endswith('_drift')] if cohort=='changed_user' else sim.SCENARIOS
    shape = (1,2) if len(scenarios)==2 else (2,3)
    fig, axes = plt.subplots(*shape,figsize=(14,5) if shape[0]==1 else (16,9),layout='constrained',squeeze=False)
    for axis, scenario in zip(axes.flat,scenarios):
        for policy in sim.POLICIES:
            selected = sorted([row for row in rows if row['scenario']==scenario and
                row['policy']==policy and row['cohort']==cohort],key=lambda row:int(row['local_interaction']))
            x = [int(row['local_interaction']) for row in selected]
            axis.plot(x,[float(row['mean']) for row in selected],color=COLORS[policy],
                      linestyle=STYLES[policy],linewidth=1.6)
            axis.fill_between(x,[float(row['ci95_low']) for row in selected],
                              [float(row['ci95_high']) for row in selected],color=COLORS[policy],alpha=.07)
        axis.set(title=TITLES[scenario],xlabel='User-local interactions since change' if cohort=='changed_user'
                 else 'User-local interactions since arrival',ylabel='Rolling-10 normalized expected gap (lower is better)')
        axis.set_ylim(0,1); axis.grid(alpha=.2)
        if cohort=='changed_user':
            axis.axhline(.2,color='black',alpha=.4,linestyle=':')
    for axis in list(axes.flat)[len(scenarios):]:
        axis.axis('off')
    fig.suptitle('SYNTHETIC — '+('Adaptation after preference reversal' if cohort=='changed_user'
                                else 'New-user cold start')+'\n30 seed means; pointwise 95% t intervals',fontsize=15)
    legend(fig); finish(fig,target,'adaptation' if cohort=='changed_user' else 'cold-start')


def plot_timing(output,target):
    rows = read(output/'timing-summary.csv')
    fig,axis=plt.subplots(figsize=(13,6),layout='constrained')
    for index,policy in enumerate(sim.POLICIES):
        selected = [row for row in rows if row['policy']==policy and row['metric']=='processing_mean_us']
        lookup = {row['scenario']:row for row in selected}
        x = sim.np.arange(len(sim.SCENARIOS))+(index-3)*.105
        y = sim.np.array([float(lookup[s]['mean']) for s in sim.SCENARIOS])
        lower = sim.np.array([float(lookup[s]['ci95_low']) for s in sim.SCENARIOS])
        upper = sim.np.array([float(lookup[s]['ci95_high']) for s in sim.SCENARIOS])
        axis.errorbar(x,y,yerr=[y-lower,upper-y],fmt='o',color=COLORS[policy],capsize=3,label=LABELS[policy])
    axis.set_xticks(range(len(sim.SCENARIOS)),[s.replace('_','\n') for s in sim.SCENARIOS])
    axis.set(yscale='log',ylabel='Choose + observe wall time, microseconds / interaction',
             title='SYNTHETIC — processing time, mean and 95% seed CI\nIncludes features and ridge fitting; four concurrent workers; excludes DB / HTTP')
    axis.grid(axis='y',alpha=.2)
    legend(fig); finish(fig,target,'processing-time')


def main(output):
    output=Path(output); runner.check(output)
    result=json.loads((output/'run.json').read_text())
    if result['status']!='complete':
        raise RuntimeError('Run is not complete')
    for name,expected in result['artifact_sha256'].items():
        if sim.fingerprint(output/name)!=expected:
            raise RuntimeError('Measured artifact changed: '+name)
    target=output/'figures'; target.mkdir(exist_ok=True)
    plot_curves(output,target,'cumulative_reward','Cumulative realized reward','cumulative-reward')
    plot_curves(output,target,'average_reward','Average realized reward','average-reward')
    plot_curves(output,target,'cumulative_pseudo_regret','Cumulative pseudo-regret','cumulative-regret')
    plot_local(output,target,'changed_user'); plot_local(output,target,'new_user')
    plot_timing(output,target)
    sim.dump_json(output/'figure-manifest.json',dict(matplotlib=matplotlib.__version__,
        files={str(path.relative_to(output)):sim.fingerprint(path) for path in sorted(target.iterdir())}))
    print('Saved six figures, PNG + SVG, simulation results only')


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--output',type=Path,default=runner.DEFAULT_OUTPUT)
    main(parser.parse_args().output)
