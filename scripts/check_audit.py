"""Small regression checks for data quality gates; generated rows are synthetic fixtures."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from audit_dataset import audit

def main():
 features=dict(puzzle_rating=1000,solution_plies=1,theme_fork=0,theme_pin=0,theme_mate=1,prior_count=0,prior_no_hint_rate=.5,prior_mean_hints=0,prior_median_duration_ms=60000,theme_mastery=.5)
 rows=[]
 for i,split in enumerate(['train','validation','test'],1):
  rows.append(dict(attempt_id=f'fixture-{i}',user_id='fixture-user',puzzle_id=f'fixture-puzzle-{i}',position_group=f'group-{i}',status='solved_no_hint',label=1,source='real',consent=True,started_at=f'2026-11-{i:02}T00:00:00Z',ended_at=f'2026-11-{i:02}T00:00:10Z',duration_ms=10000,hint_count=0,split=split,features_as_of=f'2026-11-{i:02}T00:00:00Z',features=features))
 # source=real here tests validation only: these are NOT collected interactions.
 with TemporaryDirectory() as folder:
  path=Path(folder)/'fixture.jsonl'
  def run(data,minimum=1):
   path.write_text('\n'.join(json.dumps(x) for x in data),encoding='utf-8')
   return audit(path,minimum)
  assert run(rows)['passed']
  assert not run(rows,1000)['passed']
  for key,value in [('source','synthetic'),('label',0),('consent',False),('hint_count',1),('duration_ms',1),('features_as_of','2026-11-02T00:00:00Z')]:
   bad=deepcopy(rows);bad[0][key]=value
   assert not run(bad)['passed'],key
  bad=deepcopy(rows);bad[1]['position_group']=bad[0]['position_group']
  assert not run(bad)['passed']
  assert not run(rows+[rows[0]])['passed']
  bad=deepcopy(rows);bad[0]['features']['prior_count']=-1
  assert not run(bad)['passed']
 print('PASS: audit accepts valid fixture; rejects insufficient train, source/consent/label/hints/time, group leakage, duplicates and invalid features. No real dataset collected.')

if __name__=='__main__':main()
