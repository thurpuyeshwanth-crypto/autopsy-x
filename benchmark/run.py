"""Score AUTOPSY X on incidents with known causes.

    python benchmark/run.py                             rules only, no packages needed
    python benchmark/run.py --model qwen2.5-coder:7b    also asks a local Ollama model
    python benchmark/run.py --model groq/openai/gpt-oss-120b --set languages    or an online one

Results are written to benchmark/results.
"""
import argparse, json, re, sys, time
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here.parent), str(here.parent/'plugin')]
from autopsy_core import analyse

GROUPS = {'covered':'Cause is in the guide', 'outside':'Cause is not in the guide', 'healthy':'Nothing failed'}
SETS = {'first':'First 20', 'new':'New 20', 'languages':'Other languages 30'}  # the new set was written before the rules were changed
NO_ANSWER = 'No valid model answer'


def load():
    answers = json.loads((here/'answers.json').read_text(encoding='utf8'))
    return {name: (answer, {p.name: p.read_text(encoding='utf8') for p in sorted((here/'cases'/name).iterdir())})
            for name, answer in answers.items()}


def score_rules(answer, files):
    start = time.perf_counter()
    a = analyse(files)
    seconds = time.perf_counter() - start
    flagged = [e[0] for e in a['errors']]
    found = {s.split(' · ')[0] for s in a['suspects']}
    return dict(said=a['cause'], correct=a['cause'] == answer['expected'], seconds=seconds,
                evidence=bool(set(flagged) & set(answer['key_lines'])) if answer['key_lines'] else None,
                located=bool({l[0] for l in a['locations']} & set(answer['fails_at'])) if answer.get('fails_at') else None,
                false_alarms=sum(bool(re.search(r'\b(INFO|DEBUG)\b', e[3])) for e in a['errors']),
                leaks_found=len(found & set(answer['leaks'])), leaks_wrong=len(found - set(answer['leaks'])),
                leaks_missed=len(set(answer['leaks']) - found))


def score_model(answer, files, model):
    from app import investigate  # needs the packages in requirements.txt
    start = time.perf_counter()
    row = investigate(files, model)['agents']['Root cause analyst']
    seconds = time.perf_counter() - start
    if row['engine'] != model:  # the app fell back to rules: never count that as a model answer
        return dict(said=NO_ANSWER, correct=False, seconds=seconds, evidence=False if answer['key_lines'] else None)
    return dict(said=row['finding'], correct=bool(re.search(answer['accept'], row['finding'], re.I)), seconds=seconds,
                evidence=bool(set(row['evidence']) & set(answer['key_lines'])) if answer['key_lines'] else None)


def report(engine, answers, rows):
    sets = list(dict.fromkeys(a['set'] for a in answers.values()))
    def line(label, value):
        cells = [value([(answers[n], r) for n, r in rows.items() if answers[n]['set'] == s]) for s in sets]
        text.append('| ' + ' | '.join([label, *cells]) + ' |')
    def share(items):
        items = list(items)
        return f'{sum(items)}/{len(items)}'
    text = [f'# Benchmark: {engine}', '', '| Measure | ' + ' | '.join(SETS[s] for s in sets) + ' |', '|---' * (len(sets) + 1) + '|']
    line('Correct diagnosis', lambda rs: share(r['correct'] for _, r in rs))
    for group, label in GROUPS.items():
        line(label, lambda rs: share(r['correct'] for a, r in rs if a['group'] == group))
    line('Points to a line that shows the failure', lambda rs: share(r['evidence'] for _, r in rs if r['evidence'] is not None))
    if engine != 'rules':
        line('Answers received', lambda rs: share(r['said'] != NO_ANSWER for _, r in rs))
    if engine == 'rules':
        line('Finds the failing code line', lambda rs: share(r['located'] for _, r in rs if r['located'] is not None) if any(r['located'] is not None for _, r in rs) else 'not labelled')
        total = lambda rs, key: sum(r[key] for _, r in rs)
        line('Leaks found', lambda rs: f"{total(rs, 'leaks_found')}/{total(rs, 'leaks_found') + total(rs, 'leaks_missed')}")
        line('Correct code flagged as a leak', lambda rs: str(total(rs, 'leaks_wrong')))
        line('INFO lines counted as errors', lambda rs: str(total(rs, 'false_alarms')))
    line('Average time', lambda rs: f"{sum(r['seconds'] for _, r in rs) / len(rs):.4f} s")
    text += ['', '| Incident | Expected | Answer | Correct |', '|---|---|---|---|']
    for name, r in rows.items():
        said = ' '.join(r['said'].split()).replace('|', '\\|')
        text.append(f"| {name} | {answers[name]['expected']} | {said} | {'yes' if r['correct'] else '**no**'} |")
    if engine != 'rules':
        text += ['', 'Model answers are marked by searching for expected words, so read each answer before quoting the score. '
                 'For causes outside the guide the model must name the real cause, while the rules only have to abstain, so compare those rows with care. The model also sees the lead from the rules, so this scores both together.']
    return '\n'.join(text) + '\n'


def main():
    sys.stdout.reconfigure(encoding='utf8')
    args = argparse.ArgumentParser(description='Score AUTOPSY X on incidents with known causes.')
    args.add_argument('--model', help='model to score as well: an Ollama name, or an online one such as groq/openai/gpt-oss-120b')
    args.add_argument('--set', choices=SETS, help='score one set only, which helps with free daily limits')
    chosen = args.parse_args()
    model = chosen.model
    cases = {n: c for n, c in load().items() if chosen.set in (None, c[0]['set'])}
    answers = {name: answer for name, (answer, _) in cases.items()}
    (here/'results').mkdir(exist_ok=True)
    for engine in ['rules'] + ([model] if model else []):
        rows = {}
        for name, (answer, files) in cases.items():
            rows[name] = score_rules(answer, files) if engine == 'rules' else score_model(answer, files, model)
            if engine != 'rules':
                if '/' in model:
                    time.sleep(7)  # free tiers allow about 10 requests a minute
                print(f"{name}: {rows[name]['seconds']:.0f} s", flush=True)
        text = report(engine, answers, rows)
        path = here/'results'/(re.sub(r'[^\w.-]', '-', engine) + (f'-{chosen.set}' if chosen.set else '') + '.md')
        path.write_text(text, encoding='utf8')
        print(text, f'Saved to {path}', sep='\n')


if __name__ == '__main__':
    main()
