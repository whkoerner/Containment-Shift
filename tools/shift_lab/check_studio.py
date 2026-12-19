"""Read-only regression probes for a separate PR 19 checkout. Uses temporary jobs only."""
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tools/workforce2/app'))
import pipeline
import wfdb

with tempfile.TemporaryDirectory() as tmp:
    with patch('pipeline.time.strftime', return_value='20261218-120000'):
        path = pipeline.submit(tmp, 'a modular corridor')
        try:
            pipeline.submit(tmp, 'second modular corridor')
            collision = False
        except FileExistsError:
            collision = True
    job = pipeline.Job(path)
    for stage in job.j['stages']:
        if stage['name'] not in ('room_qa', 'gate'):
            stage.update(status='done', attempts=1)
    job.stage('room_qa').update(status='running', attempts=pipeline.MAX_TRIES)
    job.save()
    with patch.object(pipeline, 'run_stage', side_effect=RuntimeError('no external tools')):
        result = pipeline.run(path, {'fixture': True}).j
    a = wfdb.DB(str(Path(tmp) / 'fixture.db'))
    b = wfdb.DB(str(Path(tmp) / 'fixture.db'))
    key = a.add('fixture', 'TEST', 1, 'hash')
    readers = a.next_pending()['id'], b.next_pending()['id']
    a.set(key, 'running')
    recovered = b.recover()
    a.c.close()
    b.c.close()
    print('Same-second collision', collision, 'DB readers', readers, 'requeued', recovered)
    print('Interrupted QA', job.stage('room_qa')['status'], result['state'], result.get('verdict'))
    if collision or result['state'] == 'completed' or (result.get('verdict') or {}).get('gameplay_ready'):
        sys.exit(1)
