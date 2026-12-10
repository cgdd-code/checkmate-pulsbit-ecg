# Third-party notices / Hinweise zu Fremdkomponenten

Checkmate Pulsbit ECG is licensed under GPL-3.0-or-later (see `LICENSE`). The built programs (Windows ZIP, macOS
app) contain the following independent open-source components, used unchanged. Their authors have no affiliation
with this project and have not reviewed or endorsed it. The full license texts are also included in each package's
metadata (`*.dist-info/licenses`) where the package provides them.

## Analysis engine: NeuroKit2

- Project: https://github.com/neuropsychology/NeuroKit – used as the optional second analysis engine.
- Reference: Makowski, D., Pham, T., Lau, Z. J., Brammer, J. C., Lespinasse, F., Pham, H., Schölzel, C., &
  Chen, S. H. A. (2021). NeuroKit2: A Python toolbox for neurophysiological signal processing. *Behavior Research
  Methods*, 53(4), 1689–1696. https://doi.org/10.3758/s13428-020-01516-y

```
MIT License

Copyright (c) 2020, Dominique Makowski

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Further components

| Component | License | Project |
|---|---|---|
| Qt for Python (PySide6) and Qt | LGPL-3.0 | https://www.qt.io/qt-for-python |
| NumPy | BSD-3-Clause | https://numpy.org |
| SciPy | BSD-3-Clause | https://scipy.org |
| bleak | MIT | https://github.com/hbldh/bleak |
| hidapi (Python binding and C library) | BSD-style / GPL-3.0 / HIDAPI license (choice) | https://github.com/trezor/cython-hidapi |
| platformdirs | MIT | https://github.com/tox-dev/platformdirs |
| pandas (via NeuroKit2) | BSD-3-Clause | https://pandas.pydata.org |
| scikit-learn (via NeuroKit2) | BSD-3-Clause | https://scikit-learn.org |
| PyWavelets (via NeuroKit2) | MIT AND BSD-3-Clause | https://github.com/PyWavelets/pywt |
| matplotlib (via NeuroKit2) | Matplotlib license (PSF-based) | https://matplotlib.org |
| Python | PSF License | https://www.python.org |

Built with PyInstaller (GPL-2.0 with bootloader exception), https://pyinstaller.org.
