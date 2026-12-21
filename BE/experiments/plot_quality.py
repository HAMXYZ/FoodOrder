"""Standalone scientific plots from saved experiment CSV; never changes metrics."""
import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

LABELS={'LinUCB_v1':'V1 shared (57)', 'LinUCB_v2':'V2 user (91)', 'Greedy':'Greedy (91)',
        'Catalog35_ablation':'Catalog-only (35)', 'V2_no_decay_ablation':'V2, no decay',
        'Hybrid18_Popularity_tuned':'Hybrid tuned (18)', 'Reduced18_tuned':'Reduced tuned (18)',
        'Regularized91_tuned':'Lambda tuned (91)', 'Random':'Random (50 seeds)', 'Popularity':'Popularity'}
COLORS={'LinUCB_v2':'#d96817','Popularity':'#247b54','Random':'#697487'}


def load(path):
    with Path(path).open(newline='',encoding='utf-8') as stream:return list(csv.DictReader(stream))


def save(fig,folder,name):
    fig.savefig(folder/f'{name}.svg',bbox_inches='tight')
    fig.savefig(folder/f'{name}.png',dpi=160,bbox_inches='tight')
    plt.close(fig)


def plot(folder):
    folder=Path(folder)
    out=folder/'figures';out.mkdir(exist_ok=True)
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    metrics=[row for row in load(folder/'test-metrics.csv') if row['scenario']=='main']
    users=[row for row in load(folder/'user-metrics.csv') if row['scenario']=='main' and int(row['positive_user'])]
    names=[row['model'] for row in metrics]
    rng=np.random.default_rng(917)
    intervals=[]
    for name in names:
        values=np.array([float(row['ndcg_at5']) for row in users if row['model']==name])
        boot=rng.choice(values,size=(10000,len(values)),replace=True).mean(axis=1)
        intervals.append((float(np.quantile(boot,.025)),float(np.quantile(boot,.975))))
    means=np.array([float(row['ndcg_at5']) for row in metrics])
    lower=np.maximum(0,means-np.array([row[0] for row in intervals]))
    upper=np.maximum(0,np.array([row[1] for row in intervals])-means)
    fig,ax=plt.subplots(figsize=(11,5.4))
    ax.bar(range(len(names)),means,color=[COLORS.get(name,'#526ab0') for name in names])
    ax.errorbar(range(len(names)),means,yerr=[lower,upper],fmt='none',ecolor='#242833',capsize=3)
    ax.set_xticks(range(len(names)),[LABELS[name] for name in names],rotation=35,ha='right')
    ax.set_ylabel('Binary NDCG@5')
    ax.set_ylim(0,min(1,float((means+upper).max())+.08))
    ax.set_title('Temporal test: 93 ratings, 20 users with positive holdout\n95% user-bootstrap intervals; descriptive, sparse-label evaluation')
    ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
    save(fig,out,'test-ndcg')

    diagnostics=load(folder/'validation-diagnostics.csv')
    baseline=[row for row in diagnostics if row['model']=='LinUCB_v2']
    fig,axes=plt.subplots(1,2,figsize=(12,5),layout='constrained')
    axes[0].hist([int(row['user_history_n']) for row in baseline],bins=np.arange(2.5,14.5),color='#d96817',rwidth=.8)
    axes[0].set_xlabel('Observed FIT ratings per user');axes[0].set_ylabel('Users')
    axes[0].set_title('91 nominal dimensions\nMean 7.125 FIT ratings per user')
    chosen=['LinUCB_v2','Regularized91_tuned','Reduced18_tuned']
    for offset,key in enumerate(['rank','effective_df']):
        values=[np.mean([float(row[key]) for row in diagnostics if row['model']==name]) for name in chosen]
        axes[1].bar(np.arange(3)+(offset-.5)*.3,values,width=.3,label=key)
    axes[1].set_xticks(range(3),[LABELS[name] for name in chosen],rotation=20,ha='right')
    axes[1].set_title('Mean rank and effective\nfitted degrees of freedom')
    handles,labels=axes[1].get_legend_handles_labels()
    fig.legend(handles,labels,loc='outside lower center',ncol=2)
    axes[1].grid(axis='y',alpha=.2)
    save(fig,out,'capacity-and-data')

    selection=json.loads((folder/'selection.json').read_text())
    selected=selection['chosen']['Regularized91_tuned']['spec']
    search=[row for row in load(folder/'validation-search.csv') if row['family']=='Regularized91_tuned' and float(row['decay'])==selected['decay']]
    alphas=sorted({float(row['alpha']) for row in search});lambdas=sorted({float(row['regularization']) for row in search})
    values=np.zeros((len(alphas),len(lambdas)))
    for row in search:values[alphas.index(float(row['alpha'])),lambdas.index(float(row['regularization']))]=float(row['ndcg_at5'])
    fig,ax=plt.subplots(figsize=(7,4.5))
    im=ax.imshow(values,cmap='YlGnBu',aspect='auto')
    ax.set_xticks(range(len(lambdas)),[str(value) for value in lambdas]);ax.set_xlabel('lambda')
    ax.set_yticks(range(len(alphas)),[str(value) for value in alphas]);ax.set_ylabel('alpha')
    for i in range(len(alphas)):
        for j in range(len(lambdas)):ax.text(j,i,f'{values[i,j]:.3f}',ha='center',va='center',color='white' if values[i,j]>values.mean() else 'black')
    ax.set_title(f'Validation only: V2 regularization search, decay={selected["decay"]}')
    fig.colorbar(im,ax=ax,label='NDCG@5');save(fig,out,'validation-alpha-lambda')

    curve=load(folder/'validation-learning-curve.csv')
    fig,ax=plt.subplots(figsize=(8,4.5))
    for name in sorted({row['model'] for row in curve}):
        points=sorted([row for row in curve if row['model']==name],key=lambda row:int(row['train_rows']))
        ax.plot([int(row['train_rows']) for row in points],[float(row['ndcg_at5']) for row in points],marker='o',label=LABELS[name])
    ax.set_xlabel('Earlier FIT ratings retained');ax.set_ylabel('Validation NDCG@5')
    ax.set_title('Exploratory learning curve; parameters remain validation-selected')
    ax.legend(fontsize=8);ax.grid(alpha=.2);save(fig,out,'validation-learning-curve')

    latency=load(folder/'latency.csv')
    fig,ax=plt.subplots(figsize=(10,4.5))
    med=np.array([float(row['core_score_us_p50']) for row in latency]);p95=np.array([float(row['core_score_us_p95']) for row in latency])
    ax.bar(range(len(latency)),med,color=[COLORS.get(row['model'],'#526ab0') for row in latency])
    ax.errorbar(range(len(latency)),med,yerr=[np.zeros(len(latency)),p95-med],fmt='none',ecolor='#202632',capsize=3)
    ax.set_xticks(range(len(latency)),[LABELS[row['model']] for row in latency],rotation=35,ha='right')
    ax.set_ylabel('Microseconds per user, median to p95')
    ax.set_title('Common NumPy scoring kernel; excludes DB/HTTP/features/serialization')
    save(fig,out,'core-latency')

    fig,ax=plt.subplots(figsize=(8,4.8))
    for row in metrics:
        if row['model'] not in ['Random','Popularity','LinUCB_v2','Greedy','Hybrid18_Popularity_tuned']:continue
        x=float(row['reward_label_coverage_at5']);y=float(row['observed_reward_conditional_at5'])
        ax.scatter(x,y,s=45,color=COLORS.get(row['model'],'#526ab0'))
        ax.annotate(LABELS[row['model']],(x,y),xytext=(4,3),textcoords='offset points',fontsize=8)
    ax.set_xlabel('Fraction of recommended slots with observed test labels')
    ax.set_ylabel('Mean observed reward conditional on a label')
    ax.set_title('Selection-biased descriptive reward, NOT online policy value\nTrue reward and cumulative regret are not identifiable here')
    ax.grid(alpha=.2);save(fig,out,'reward-and-label-coverage')
    hashes={str(path.relative_to(folder)):hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(out.glob('*'))}
    (folder/'figure-manifest.json').write_text(json.dumps(dict(matplotlib=matplotlib.__version__,files=hashes),indent=2)+'\n')
    print(f'Saved {len(hashes)} plot files.')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',default='qa/evidence/linucb-quality')
    plot(parser.parse_args().output)
