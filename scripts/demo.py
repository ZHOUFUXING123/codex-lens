"""Synthetic usage for an offline tour and the WebKit smoke test."""
from datetime import datetime, timedelta, timezone
from random import Random


def demo_report():
    now = datetime.now(timezone.utc)
    rng = Random(483)
    projects = ['Atlas', 'Orbit', 'Harbor', 'Canvas']
    tasks = ['Render a map legend', 'Compare query plans', 'Update the search index',
             'Test chart keyboard shortcuts', 'Add a distance filter', 'Review translations',
             'Plan the release', 'Refactor color tokens', 'Document the parser',
             'Check import times', 'Improve the settings panel', 'Trace a cache miss']
    models = ['gpt-5.6-sol', 'gpt-6-astra', 'gpt-5.6-terra']
    records, review, background = [], [], []
    for day in range(14):
        date = (now.astimezone().date() - timedelta(days=13-day)).isoformat()
        for i in range(18 + (day*13 % 29)):
            task = rng.randrange(len(tasks))
            model = models[task % len(models)]
            output = rng.randint(80, 1600)
            inputs = rng.randint(500, 16000) * (task % 4 + 1)
            cached = int(inputs * (0.55 + task * 0.032))
            duration = round(output / rng.randint(30, 140), 2)
            clock = f'{8+i//4:02d}:{i%4*15:02d}'
            stamp = datetime.fromisoformat(date + 'T' + clock).astimezone().isoformat()
            row = dict(id=f'{day}-{i}', timestamp=stamp, date=date, time=clock,
                       taskId=f'demo-{task}', turnId=f'{day}-{i}', task=tasks[task],
                       project=projects[task % 4], model=model, expected=model,
                       modelSource='request', usageSource='request', effort='high',
                       input=inputs, output=output, cached=cached, reasoning=0,
                       total=inputs+output, durationSeconds=duration, speedOutput=output)
            records.append(row)
            if i % 5 == 0:
                review.append(dict(row, model='codex-auto-review'))
            if i % 9 == 0:
                feature = ['thread_title', 'thread_description', 'thread_summary'][day % 3]
                background.append(dict(row, model='gpt-6-luna', status='success', feature=feature,
                                       input=140, cached=0, output=10, total=150))
    cache = dict(hits=0, append=0, full=0, bytes=0, seconds=0)
    meta = dict(generatedAt=now.isoformat(), cache=cache, mode='demo',
                coverage=dict(filesSeen=0, malformedLines=0))
    quota = dict(observedAt=now.isoformat())
    for key, hours, used in [('five', 3, 28), ('week', 98, 43)]:
        quota[key] = dict(used=used, seconds=hours*3600, source='demo',
                          resetsAt=(now+timedelta(hours=hours)).isoformat())
    supplement = dict(review=review, background=background, duplicates=[], unverified=[],
                      runtime=[], history=[], missing=[], earliest=records[0]['date'],
                      desktop=dict(bad=0, available=True))
    return dict(records=records, quota=quota, meta=meta, supplement=supplement)
