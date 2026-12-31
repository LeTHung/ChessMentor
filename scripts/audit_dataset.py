"""Audit real terminal first-exposure JSONL. Does not prove feature causality."""
import argparse
from collections import Counter
from datetime import datetime
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TERMINAL = {'solved_no_hint','solved_with_hint','failed','abandoned','timeout'}

def timestamp(value):
 if not isinstance(value,str) or not value.endswith('Z'):
  raise ValueError('timestamp must be UTC ISO8601 Z')
 return datetime.fromisoformat(value.replace('Z','+00:00'))

def audit(path, minimum_train=1000):
 counts=Counter(); errors=[]; ids=set(); exposure=set(); groups={}; times={k:[] for k in ['train','validation','test']}
 feature_names=set(json.loads((ROOT/'contracts/v1.json').read_text(encoding='utf-8'))['entities']['FeatureVector'])
 with Path(path).open(encoding='utf-8') as stream:
  for number,line in enumerate(stream,1):
   try:
    row=json.loads(line)
    for field in ['attempt_id','user_id','puzzle_id','position_group']:
     if not isinstance(row[field],str) or not row[field]: raise ValueError(f'{field} required')
    if row['attempt_id'] in ids: raise ValueError('duplicate attempt_id')
    ids.add(row['attempt_id'])
    pair=(row['user_id'],row['position_group'])
    if pair in exposure: raise ValueError('duplicate first exposure')
    exposure.add(pair)
    if row['source']!='real' or row['consent'] is not True: raise ValueError('not real/consented')
    if row['status'] not in TERMINAL: raise ValueError('not terminal')
    if type(row['label']) is not int or row['label'] != int(row['status']=='solved_no_hint'): raise ValueError('label inconsistent')
    hints=row['hint_count']
    if type(hints) is not int or not 0<=hints<=1: raise ValueError('invalid hints')
    if (row['status']=='solved_no_hint' and hints!=0) or (row['status']=='solved_with_hint' and hints==0): raise ValueError('status/hints mismatch')
    start,end=timestamp(row['started_at']),timestamp(row['ended_at'])
    if end<start or timestamp(row['features_as_of'])!=start: raise ValueError('invalid time/cutoff')
    duration=row['duration_ms']
    if type(duration) is not int or duration<0 or abs((end-start).total_seconds()*1000-duration)>1: raise ValueError('duration mismatch')
    if duration>=300000 and row['status']!='timeout': raise ValueError('late result')
    if row['status']=='timeout' and duration<300000: raise ValueError('early timeout')
    split=row['split']
    if split not in times: raise ValueError('invalid split')
    features=row['features']
    if set(features)!=feature_names: raise ValueError('feature schema mismatch')
    if any(type(v) not in (int,float) or not math.isfinite(v) for v in features.values()): raise ValueError('non-finite feature')
    for f in ['theme_fork','theme_pin','theme_mate']:
     if features[f] not in (0,1): raise ValueError('invalid theme')
    for f in ['prior_no_hint_rate','theme_mastery']:
     if not 0<=features[f]<=1: raise ValueError('invalid probability feature')
    for f in ['prior_count','prior_mean_hints','prior_median_duration_ms']:
     if features[f]<0: raise ValueError('negative history')
    if features['solution_plies']<1: raise ValueError('empty line')
    group=row['position_group']
    if group in groups and groups[group]!=split: raise ValueError('position group crosses splits')
    groups[group]=split
    times[split].append(start);counts[split]+=1;counts['label_'+str(row['label'])]+=1
   except (KeyError,ValueError,TypeError) as exc:
    errors.append(f'line {number}: {exc}')
 for earlier,later in [('train','validation'),('validation','test'),('train','test')]:
  if times[earlier] and times[later] and max(times[earlier])>=min(times[later]): errors.append(f'non chronological {earlier}/{later}')
 for split in times:
  if not counts[split]: errors.append(f'empty split {split}')
 if counts['train']<minimum_train: errors.append(f'train {counts["train"]} < {minimum_train}')
 return {'valid_counts':dict(counts),'invalid_count':len(errors),'errors':errors,'passed':not errors}

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('path',type=Path)
 parser.add_argument('--minimum-train',type=int,default=1000)
 args=parser.parse_args()
 if args.minimum_train<0: parser.error('minimum-train must be nonnegative')
 result=audit(args.path,args.minimum_train)
 print(json.dumps(result,ensure_ascii=False,indent=2))
 raise SystemExit(0 if result['passed'] else 1)

if __name__=='__main__':main()
