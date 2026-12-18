# Asset Studio acceptance (REAL Windows laptop run)

Started 2026-12-18 04:05, 790 s. Workspace C:\Users\whkoe\Desktop\ContainmentShift-Workforce2\production-studio-acceptance (disposable).

| id | check | result | detail |
|---|---|---|---|
| A1 | import one concept image | PASS | CS-0001; original stored byte-identical |
| A2 | multiple reference views of one asset grouped into one concept | PASS | {'groups': [{'files': ['pump_front.png', 'pump_side.png', 'pump_three-quarter.png'], 'why': 'same base name'}], 'note': ''} |
| A3 | batch of independent concepts -> separate jobs (generic ChatGPT names kept apart) | PASS | {'auto': [['ChatGPT Image Dec 18_ 2026_ 01_00_00 AM.png'], ['ChatGPT Image Dec 18_ 2026_ 01_01_00 AM.png'], ['ChatGPT Image Dec 18_ 2026_ 01_02_00 AM.png']], 'note': "3 image(s) have generic names (e.g. ChatGPT downloads); kept separate. Use 'Ask Ollama' or regroup by hand if they show the same asse |
| A3b | Ollama grouping suggestion (pump views together, wall apart) | PASS | {'groups': [['a.png', 'c.png'], ['b.png']], 's': 11.2, 'err': None} |
| A4 | extract description from a concept image with the local vision model | PASS | {'seconds': 22.1, 'name': 'CONTAINMENT SHIFT', 'category': 'ASSET PRODUCTION PACKAGE – TEST ENTITY (PRACTICE)', 'text_chars': 3500, 'dims': {'x': 2.4, 'y': 1.4, 'z': 1.2}, 'conflicts': [], 'error': None} |
| A5 | edit incorrect extracted information (saved, original artwork unchanged) | PASS | {'before_category': None, 'after': 'creature'} |
| A6 | owner approval (hash-bound; wrong typed ID refused) [TEST FIXTURE approval typed by the harness] | PASS | approved for production by owner (hash verified) |
| P3 | phase crashed | FAIL | line 489, in open     response = self._open(req, data)   File "C:\Python315\Lib\urllib\request.py", line 506, in _open     result = self._call_chain(self.handle_open, protocol, protocol +                               '_open', req)   File "C:\Python315\Lib\urllib\request.py", line 466, in _call_chai |
| P4 | phase crashed | FAIL | line 489, in open     response = self._open(req, data)   File "C:\Python315\Lib\urllib\request.py", line 506, in _open     result = self._call_chain(self.handle_open, protocol, protocol +                               '_open', req)   File "C:\Python315\Lib\urllib\request.py", line 466, in _call_chai |
| P5 | phase crashed | FAIL | line 489, in open     response = self._open(req, data)   File "C:\Python315\Lib\urllib\request.py", line 506, in _open     result = self._call_chain(self.handle_open, protocol, protocol +                               '_open', req)   File "C:\Python315\Lib\urllib\request.py", line 466, in _call_chai |
| P6 | phase crashed | FAIL | line 489, in open     response = self._open(req, data)   File "C:\Python315\Lib\urllib\request.py", line 506, in _open     result = self._call_chain(self.handle_open, protocol, protocol +                               '_open', req)   File "C:\Python315\Lib\urllib\request.py", line 466, in _call_chai |
| P7 | phase crashed | FAIL | line 489, in open     response = self._open(req, data)   File "C:\Python315\Lib\urllib\request.py", line 506, in _open     result = self._call_chain(self.handle_open, protocol, protocol +                               '_open', req)   File "C:\Python315\Lib\urllib\request.py", line 466, in _call_chai |
| P8 | phase crashed | FAIL | line 489, in open     response = self._open(req, data)   File "C:\Python315\Lib\urllib\request.py", line 506, in _open     result = self._call_chain(self.handle_open, protocol, protocol +                               '_open', req)   File "C:\Python315\Lib\urllib\request.py", line 466, in _call_chai |

PASS 7 / 13