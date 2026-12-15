"""Inspect or switch Pria's volatile controller. No flash writes."""
import argparse
import json
from urllib.request import Request, urlopen

def mode(host, desired):
    params=dict(enabled=desired!='off')
    if desired in ('cut','original'):
        params['presence_cut']=desired=='cut'
    if desired=='balanced':
        if 'balanced' not in mode(host,'status'):
            raise RuntimeError('Install the balanced build before selecting this mode')
        params['balanced']=True
    body=None if desired=='status' else json.dumps(params).encode()
    request=Request('http://'+host+'/api/pria',body,{'Content-Type':'application/json'})
    with urlopen(request,timeout=6) as response:
        result=json.load(response)
    if desired in ('original','cut') and result.get('balanced'):
        raise RuntimeError('Bass trim still active')
    if desired!='status' and any(result.get(k)!=v for k,v in params.items()):
        raise RuntimeError('Mode switch failed')
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('host')
    parser.add_argument('action',choices=['status','on','off','cut','original','balanced'])
    args=parser.parse_args()
    print(json.dumps(mode(args.host,args.action),indent=2))
