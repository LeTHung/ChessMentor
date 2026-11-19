"""Check required docs, relative links, DSL structure and example references."""
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = {
 'product': 'PROJECT_OVERVIEW PRD FEATURE_SPEC USER_FLOWS',
 'architecture': 'SYSTEM_ARCHITECTURE MODULE_DESIGN DATABASE_SCHEMA API_SPECIFICATION ARCHITECTURE_DECISIONS',
 'development': 'CODING_STANDARDS PROJECT_STRUCTURE ERROR_HANDLING TESTING_STRATEGY GIT_WORKFLOW',
 'planning': 'IMPLEMENTATION_PLAN TASK_BREAKDOWN MODULE_OWNERSHIP DEPENDENCY_MAP',
 'agent': 'WORKFLOW CODE_REVIEW CONTEXT_GUIDE',
 'quality': 'ACCEPTANCE_CRITERIA DEFINITION_OF_DONE KNOWN_ISSUES',
}

def main():
 errors = []
 for group, names in REQUIRED.items():
  for name in names.split():
   p = ROOT/'docs'/group/(name+'.md')
   if not p.exists() or p.stat().st_size < 250:
    errors.append(f'Missing/empty: {p.relative_to(ROOT)}')
 for name in ['AGENTS.md','README.md','src/modules/README.md','src/shared/README.md']:
  if not (ROOT/name).is_file(): errors.append(f'Missing {name}')
 # Check project documentation, not dependency/generated trees after npm ci.
 markdown = [ROOT/'README.md', ROOT/'AGENTS.md', ROOT/'NATIVE_ENGINE_PLUGIN.md']
 markdown += list((ROOT/'docs').rglob('*.md'))
 markdown += list((ROOT/'src').rglob('*.md'))
 markdown += list((ROOT/'data/manifests').rglob('*.md'))
 for p in markdown:
  if not p.exists(): continue
  for link in re.findall(r'\]\(([^)]+)\)', p.read_text(encoding='utf-8')):
   if '://' in link or link.startswith('#'): continue
   target = (p.parent/link.split('#')[0]).resolve()
   if not target.exists(): errors.append(f'Broken link {p.relative_to(ROOT)}: {link}')
 spec = json.loads((ROOT/'contracts/v1.json').read_text(encoding='utf-8'))
 ex = json.loads((ROOT/'contracts/examples.json').read_text(encoding='utf-8'))
 assert len(spec['entities']) >= 12
 seen = set()
 for route in spec['routes']:
  key = route['method'], route['path']
  assert key not in seen, key
  seen.add(key)
  assert route['auth'] in {'public','device','profile','admin'}
 entity_examples = {'User':'user','LearnerProfile':'profile','Puzzle':'puzzle','TrainingSession':'session','Recommendation':'recommendation','Attempt':'attempt','MoveSubmission':'move_request'}
 for entity, example in entity_examples.items():
  assert set(ex[example]) == set(spec['entities'][entity]), entity
 assert ex['attempt']['session_id'] == ex['session']['id']
 assert ex['attempt']['recommendation_id'] == ex['recommendation']['id']
 assert ex['attempt']['puzzle_id'] == ex['puzzle']['id']
 assert ex['recommendation']['session_id'] == ex['session']['id']
 assert ex['session']['user_id'] == ex['user']['id'] == ex['profile']['user_id']
 assert ex['attempt']['model_version_id'] == ex['recommendation']['model_version_id']
 assert set(ex['recommendation']['feature_snapshot']) == set(spec['entities']['FeatureVector'])
 assert ex['attempt']['label'] == int(ex['attempt']['status'] == 'solved_no_hint')
 assert ex['move_request']['uci'] == ex['puzzle']['solution_uci'][0]
 ts=(ROOT/'contracts/types.ts').read_text(encoding='utf-8')
 for entity,fields in spec['entities'].items():
  match=re.search(r'export interface '+entity+r' \{([^}]+)\}',ts)
  assert match, entity
  ts_fields=set(re.findall(r'(\w+):',match.group(1)))
  assert ts_fields==set(fields), (entity,ts_fields,set(fields))
 backlog=(ROOT/'docs/planning/TASK_BREAKDOWN.md').read_text(encoding='utf-8')
 tasks={}
 for line in backlog.splitlines():
  if re.match(r'\| T\d\d \|',line):
   cells=[c.strip() for c in line.strip('|').split('|')]
   tasks[cells[0]]=re.findall(r'T\d\d',cells[2])
 assert len(tasks)==15
 def visit(task,chain):
  assert task not in chain, ('cycle',chain,task)
  for dependency in tasks[task]:
   assert dependency in tasks, dependency
   visit(dependency,chain+[task])
 for task in tasks:visit(task,[])
 if errors:
  raise SystemExit('\n'.join(errors))
 print(f'PASS: required tree, Markdown links, {len(spec["entities"])} entities, {len(seen)} routes, example references. Not a runtime/API validation.')

if __name__ == '__main__': main()
