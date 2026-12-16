"""Inspect or switch Pria's volatile controller. No flash writes."""
import argparse
import json
import time
from urllib.request import Request, urlopen

def mode(host, desired):
    params=dict(enabled=desired!='off')
    if desired in ('cut','original'):
        params['presence_cut']=desired=='cut'
    if desired in ('balanced','dynamic','clarity','concert','trial','smooth'):
        if desired not in mode(host,'status'):
            raise RuntimeError('This firmware lacks the requested mode')
        params[desired]=True
    body=None if desired=='status' else json.dumps(params).encode()
    request=Request('http://'+host+'/api/pria',body,{'Content-Type':'application/json'})
    with urlopen(request,timeout=6) as response:
        result=json.load(response)
    if desired in ('original','cut') and (result.get('balanced') or result.get('dynamic') or result.get('clarity') or result.get('concert') or result.get('trial') or result.get('smooth')):
        raise RuntimeError('Bass trim still active')
    if desired!='status' and any(result.get(k)!=v for k,v in params.items()):
        raise RuntimeError('Mode switch failed')
    return result

def limits(host, seconds):
    """Read only aggregate limiter decisions. No audio or track metadata."""
    first=mode(host,'status')
    if 'ceiling_blocks' not in first or not first['enabled']:
        raise RuntimeError('Enable the Pria controller before sampling')
    time.sleep(seconds)
    last=mode(host,'status')
    if not last['enabled'] or last['blocks'] < first['blocks']:
        raise RuntimeError('Controller reset during sample')
    names=('free','travel','peak_voltage','digital','rms_voltage','recovery')
    result={}
    for band,start,end in zip(('deep','kick','upper'),first['ceiling_blocks'],last['ceiling_blocks'],strict=True):
        counts=[(b-a)%2**32 for a,b in zip(start,end,strict=True)]
        if abs(sum(counts)-(last['blocks']-first['blocks']))>4:
            raise RuntimeError('Inconsistent sample, check playback')
        result[band]=dict(zip(names,counts,strict=True))
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('host')
    parser.add_argument('action',choices=['status','limits','on','off','cut','original','balanced','dynamic','clarity','concert','trial','smooth'])
    parser.add_argument('--seconds',type=int,default=20)
    args=parser.parse_args()
    if args.seconds<1: parser.error('Choose a positive duration')
    result=limits(args.host,args.seconds) if args.action=='limits' else mode(args.host,args.action)
    print(json.dumps(result,indent=2))
