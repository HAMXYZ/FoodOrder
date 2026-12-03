import hashlib, hmac
from decimal import Decimal

from foodorder.services.payment_security import (
    amount_to_minor_units, vnpay_sign, vnpay_verify,
    momo_create_signature, momo_ipn_verify, bank_vietqr_url,
)


def test_amount_vnd_integer():
    assert amount_to_minor_units(Decimal('35000')) == 35000


def test_reject_fractional_vnd():
    try:
        amount_to_minor_units(Decimal('10.5'))
    except ValueError:
        return
    assert False, 'fractional VND must be rejected'


def test_vnpay_signature_roundtrip(monkeypatch):
    monkeypatch.setenv('VNPAY_HASH_SECRET', 'test-secret')
    params = {'vnp_Amount': '3500000', 'vnp_TxnRef': 'FD123', 'vnp_ResponseCode': '00'}
    params['vnp_SecureHash'] = vnpay_sign(params)
    assert vnpay_verify(params)
    params['vnp_Amount'] = '1'
    assert not vnpay_verify(params)


def test_momo_create_signature_known_shape(monkeypatch):
    monkeypatch.setenv('MOMO_SECRET_KEY', 'test-secret')
    payload = {'accessKey':'a','amount':'35000','extraData':'','ipnUrl':'https://x/ipn',
      'orderId':'FD1','orderInfo':'order','partnerCode':'p','redirectUrl':'https://x/return',
      'requestId':'r','requestType':'captureWallet'}
    expected_raw = '&'.join(f'{k}={payload[k]}' for k in ('accessKey','amount','extraData','ipnUrl','orderId','orderInfo','partnerCode','redirectUrl','requestId','requestType'))
    expected = hmac.new(b'test-secret', expected_raw.encode(), hashlib.sha256).hexdigest()
    assert momo_create_signature(payload) == expected


def test_momo_ipn_verification(monkeypatch):
    monkeypatch.setenv('MOMO_SECRET_KEY', 'test-secret')
    payload = {k: str(v) for k,v in {
      'accessKey':'a','amount':'35000','extraData':'','message':'Success','orderId':'FD1',
      'orderInfo':'order','orderType':'momo_wallet','partnerCode':'p','payType':'qr',
      'requestId':'r','responseTime':'1','resultCode':'0','transId':'99'}.items()}
    keys=('accessKey','amount','extraData','message','orderId','orderInfo','orderType','partnerCode','payType','requestId','responseTime','resultCode','transId')
    raw='&'.join(f'{k}={payload[k]}' for k in keys)
    payload['signature']=hmac.new(b'test-secret',raw.encode(),hashlib.sha256).hexdigest()
    assert momo_ipn_verify(payload)
    payload['amount']='1'
    assert not momo_ipn_verify(payload)


def test_vietqr_url_is_not_payment_confirmation():
    url = bank_vietqr_url(bank_bin='970436', account_number='123456789', amount=35000,
                          add_info='FD123', account_name='FOOD ORDER')
    assert 'amount=35000' in url and 'addInfo=FD123' in url
