import csv, json, math, argparse
from pathlib import Path
from collections import Counter, defaultdict
from decimal import Decimal

FIELDS = 'annotation_id,sample_id,method,source_class,status,target_class,ignore,width,height,x1,y1,x2,y2,reason,case_tag'.split(',')
# Manually specified expectations for the supplied snapshot, before conversion.
EXPECTED = {
 'img-01-box-03': ('converted','vehicle',False,[590,198.9,640,305.3],'touch-edge'),
 'img-01-box-14': ('blocked','',False,[160.7,151.3,169.1,161.5],'small-person'),
 'img-07-box-20': ('blocked','',False,[611.9,147.2,621.7,196.7],'small-car'),
 'img-01-box-19': ('review','',True,[0,129,305,244],'crowd-person'),
 'img-05-box-37': ('review','',True,[103,68,567,171],'crowd-other'),
 'img-01-box-02': ('blocked','',False,[256.3,306.8,278.3,318.3],'outside-taxonomy'),
}

def valid(b,w,h):
 return bool(b and all(math.isfinite(v) for v in b) and 0<=b[0]<b[2]<=w and 0<=b[1]<b[3]<=h)

def proposed(a,m):
 b=a['bbox_xyxy']; w,h=a['width'],a['height']; c=a['source_class']; rule=m.get(c)
 if len(b)!=4 or not all(math.isfinite(v) for v in b):
  return 'blocked','',False,None,'Invalid coordinates'
 if a['iscrowd']==1:
  return 'review','',True,b,'Crowd: preserve ignore region'
 if not rule or rule['action']=='blocked':
  return 'blocked','',False,b,'Outside target taxonomy'
 if rule['action']=='review':
  return 'review',rule['target_class'],False,b,'Mapping requires review'
 if b[0]>=b[2] or b[1]>=b[3]:
  return 'blocked','',False,b,'Invalid geometry'
 q=[max(0,min(v,lim)) for v,lim in zip(b,[w,h,w,h])]
 if not valid(q,w,h):
  return 'blocked','',False,q,'No valid area after clipping'
 if min(Decimal(str(q[2]))-Decimal(str(q[0])),Decimal(str(q[3]))-Decimal(str(q[1])))<10:
  return 'blocked','',False,q,'Side below 10 px after clipping'
 return 'converted',rule['target_class'],False,q,'Clipped' if q!=b else 'Valid mapping and geometry'

def main():
 p=argparse.ArgumentParser(); p.add_argument('--root',type=Path,default=Path(__file__).resolve().parent); p.add_argument('--no-overlay',action='store_true'); args=p.parse_args(); root=args.root
 with (root/'evidence/mapping.csv').open(encoding='utf-8-sig',newline='') as f: m={r['source_class']:r for r in csv.DictReader(f)}
 with (root/'day16_pool/raw_source_labels.json').open(encoding='utf-8-sig') as f: data=json.load(f)
 assert len({a['raw_id'] for a in data})==len(data),'Duplicate raw_id'
 rows=[]; by=defaultdict(list); scores=Counter(); totals=defaultdict(Counter)
 for a in data:
  c=a['source_class']; b=a['bbox_xyxy']; aid=a['raw_id']; exp=EXPECTED.get(aid); tag=exp[4] if exp else ''
  base=('converted',m.get(c,{}).get('target_class') or c,False,b,'Simple rename')
  prop=proposed(a,m)
  for method,result in [('baseline',base),('proposed',prop)]+([('expected',(*exp[:4],'Manual expected'))] if exp else []):
   status,target,ignore,box,reason=result
   r=dict(annotation_id=aid,sample_id=a['sample_id'],method=method,source_class=c,status=status,target_class=target,ignore=str(ignore).lower(),width=a['width'],height=a['height'],reason=reason,case_tag=tag)
   r.update(zip(['x1','y1','x2','y2'],box if box is not None else ['']*4)); rows.append(r)
   if method!='expected':
    totals[method][status]+=1
    if status=='converted' and not ignore:
     totals[method]['invalid_geometry']+=not valid(box,a['width'],a['height'])
     totals[method]['outside_taxonomy']+=target not in {'person','vehicle'}
     totals[method]['small_box']+=bool(box and min(Decimal(str(box[2]))-Decimal(str(box[0])),Decimal(str(box[3]))-Decimal(str(box[1])))<10)
    if exp: scores[method]+=result[:4]==exp[:4]
    by[a['sample_id']].append((a,method,result))
 with (root/'evidence/annotations.csv').open('w',encoding='utf-8-sig',newline='') as f:
  writer=csv.DictWriter(f,fieldnames=FIELDS);writer.writeheader();writer.writerows(rows)
 print('Images:',len(by),'Annotations:',len(data),'CSV rows:',len(rows))
 n=sum(a['raw_id'] in EXPECTED for a in data)
 for method,t in totals.items(): print(method,dict(t),'expected matches:',f'{scores[method]}/{n}')
 if args.no_overlay:return
 from PIL import Image, ImageDraw
 manifest=root/'data_manifest.csv'
 if not manifest.exists(): print('No manifest: overlays skipped');return
 with manifest.open(encoding='utf-8-sig',newline='') as f: rights={r['sample_id']:r for r in csv.DictReader(f)}
 out=root/'evidence/overlay_samples';out.mkdir(exist_ok=True)
 count=0
 for sid,items in by.items():
  r=rights.get(sid,{})
  if r.get('rights_status')!='allowed' or r.get('share_allowed')!='yes' or r.get('role')=='excluded':continue
  a=items[0][0]; path=root/'day16_pool/images'/a['file_name']
  if not path.exists(): print('Missing image:',path);continue
  with Image.open(path) as im: im=im.convert('RGB')
  if im.size!=(a['width'],a['height']):print('Size mismatch:',path);continue
  w,h=im.size; canvas=Image.new('RGB',(w*2,h+24),'white');canvas.paste(im,(0,24));canvas.paste(im,(w,24));d=ImageDraw.Draw(canvas);d.text((5,5),'Baseline (red)',fill='black');d.text((w+5,5),'Proposed (green / yellow review)',fill='black')
  for a,method,(status,target,ignore,b,reason) in items:
   if not b or b[0]>=b[2] or b[1]>=b[3] or (method=='proposed' and status=='blocked'):continue
   offset=0 if method=='baseline' else w; color='red' if method=='baseline' else 'orange' if ignore or status=='review' else 'lime'
   x1,y1,x2,y2=[max(0,min(v,lim-1)) for v,lim in zip(b,[w,h,w,h])]; d.rectangle((x1+offset,y1+24,x2+offset,y2+24),outline=color,width=2);d.text((x1+offset,y1+24),target or 'ignore',fill=color)
  canvas.save(out/f'{sid}.jpg');count+=1
 print('Shareable overlays:',count)
if __name__=='__main__':main()
