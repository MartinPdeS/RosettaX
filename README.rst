RosettaX
========

.. image:: https://raw.githubusercontent.com/MartinPdeS/RosettaX/HEAD/docs/images/logo-light.svg#gh-light-mode-only
   :alt: RosettaX logo
   :width: 100%

.. image:: https://raw.githubusercontent.com/MartinPdeS/RosettaX/HEAD/docs/images/logo-dark.svg#gh-dark-mode-only
   :alt: RosettaX logo
   :width: 100%

Interactive fluorescence and scattering calibration workflows for flow cytometry.

|mps-pypi| |mps-downloads| |mps-pypi-release|

|mps-conda| |mps-conda-downloads| |mps-conda-release|

Use a bead-standard FCS recording to calibrate a flow cytometer. The fluorescence
workflow pairs measured peaks with reference intensities such as MESF. The
scattering workflow fits measured peaks against modeled or tabulated standards.
Review the fit, save the calibration as JSON, and apply it to other FCS files.

After installation, run ``rosettax`` to open the local browser interface, or
``rosettax --fcs-file-path sample.fcs`` to start with a recording.
The `quick-start guide <https://martinpdes.github.io/RosettaX/quickstart.html>`_
walks through both fits and links to worked Python examples. See the
`privacy policy <https://martinpdes.github.io/RosettaX/privacy.html>`_ for file storage details.

|mps-docs| |mps-python|

Installation
------------

Requires Python ``>=3.11``.

**PyPI**

.. code-block:: bash

   python -m pip install RosettaX

**Conda · martinpdes channel**

.. code-block:: bash

   conda install -c martinpdes rosettax

Documentation
-------------

Use the `RosettaX documentation <https://martinpdes.github.io/RosettaX/>`__ to work through
examples and look up the inputs and return values of individual functions.

Supported cytometers
--------------------

The `cross-device validation report <https://github.com/MartinPdeS/RosettaX/blob/HEAD/VALIDATION.md>`_
lists results for individual recordings from these instruments. Some recordings
exercise warning behavior when too few peaks resolve for automatic sizing.
The `fluorescence validation report <https://github.com/MartinPdeS/RosettaX/blob/HEAD/FLUORESCENCE_VALIDATION.md>`_
reports Automatic 1D peak counts and fitted MESF calibration R² for each detector.

.. supported-cytometers-start

.. list-table::
   :header-rows: 1
   :widths: 28 72

   * - Manufacturer
     - Cytometer models
   * - Apogee
     - A50 Micro, A60 Micro, MicroPLUS
   * - BD
     - FACSCalibur, FACSCelesta SORP, FACSLyric, FACSymphony A1, FACSymphony A5
   * - Beckman Coulter
     - CytoFLEX LX, CytoFLEX S, MoFlo Astrios
   * - Cytek
     - Aurora, Northern Lights
   * - Miltenyi Biotec
     - MACSQuant Analyzer 16
   * - Sony
     - ID7000

.. supported-cytometers-end

Citation
--------

|mps-zenodo|

To cite RosettaX, use DOI `10.5281/zenodo.19846629 <https://doi.org/10.5281/zenodo.19846629>`__.
Download the BibTeX citation from the linked Zenodo record.

Contributing
------------

|mps-ci| |mps-coverage|

For an editable source installation:

.. code-block:: bash

   git clone https://github.com/MartinPdeS/RosettaX.git
   cd RosettaX
   python -m pip install -e .

For development setup, tests, and pull requests, see the `contributing guide <https://github.com/MartinPdeS/RosettaX/blob/HEAD/CONTRIBUTING.md>`__.

Contact
-------

For questions, contact `Martin Poinsinet de Sivry-Houle <mailto:martin.poinsinet.de.sivry@gmail.com?subject=RosettaX>`__.
Send questions through the `project contact page <https://github.com/MartinPdeS>`__.

License
-------

RosettaX is licensed under `AGPL-3.0-or-later <https://github.com/MartinPdeS/RosettaX/blob/HEAD/LICENSE>`__.

Commercial licensing, support, validation, or custom deployment agreements may
be discussed with the author.

.. |mps-python| image:: https://img.shields.io/pypi/pyversions/rosettax.svg?style=flat&labelColor=282D35&logoColor=white&label=Python&logo=python&color=505E70
   :height: 22px
   :alt: Supported Python versions
   :target: https://pypi.org/project/rosettax/

.. |mps-pypi| image:: https://img.shields.io/pypi/v/rosettax.svg?style=flat&labelColor=282D35&logoColor=white&label=PyPI&logo=pypi&color=23679C
   :width: 110px
   :height: 22px
   :alt: PyPI version
   :target: https://pypi.org/project/rosettax/

.. |mps-downloads| image:: https://img.shields.io/badge/dynamic/xml?url=https%3A%2F%2Fpepy.tech%2Fbadge%2Frosettax&query=%28%2F%2F%2A%5Blocal-name%28%29%3D%27text%27%5D%29%5Blast%28%29%5D%2Ftext%28%29&style=flat&labelColor=282D35&logoColor=white&label=Total+downloads&logo=simpleanalytics&color=23679C
   :width: 165px
   :height: 22px
   :alt: Total PyPI downloads
   :target: https://pepy.tech/projects/rosettax

.. |mps-pypi-release| image:: https://img.shields.io/badge/dynamic/xml?url=https%3A%2F%2Fpypi.org%2Frss%2Fproject%2Frosettax%2Freleases.xml&query=substring%28%2Frss%2Fchannel%2Fitem%5B1%5D%2FpubDate%2C+6%2C+11%29&style=flat&labelColor=282D35&logoColor=white&label=Released&logo=pypi&color=23679C
   :width: 167px
   :height: 22px
   :alt: Latest PyPI release date
   :target: https://pypi.org/project/rosettax/#history

.. |mps-docs| image:: https://img.shields.io/github/actions/workflow/status/MartinPdeS/RosettaX/deploy_documentation.yml?style=flat&labelColor=282D35&logoColor=white&label=Docs&logo=readthedocs
   :height: 22px
   :alt: Documentation
   :target: https://martinpdes.github.io/RosettaX/

.. |mps-ci| image:: https://img.shields.io/github/actions/workflow/status/MartinPdeS/RosettaX/unit-tests.yml?style=flat&labelColor=282D35&logoColor=white&label=Tests&logo=githubactions
   :height: 22px
   :alt: Tests
   :target: https://github.com/MartinPdeS/RosettaX/actions/workflows/unit-tests.yml

.. |mps-coverage| image:: https://img.shields.io/badge/dynamic/xml?url=https%3A%2F%2Fraw.githubusercontent.com%2FMartinPdeS%2FRosettaX%2Fpython-coverage-comment-action-data%2Fbadge.svg&query=%28%2F%2F%2A%5Blocal-name%28%29%3D%27text%27%5D%29%5Blast%28%29%5D%2Ftext%28%29&style=flat&labelColor=282D35&logoColor=white&label=Coverage&logo=codecov&color=505E70
   :height: 22px
   :alt: Test coverage
   :target: https://htmlpreview.github.io/?https://github.com/MartinPdeS/RosettaX/blob/python-coverage-comment-action-data/htmlcov/index.html

.. |mps-conda| image:: https://img.shields.io/conda/vn/martinpdes/rosettax?style=flat&labelColor=282D35&logoColor=white&label=Conda&logo=anaconda&color=286A50
   :width: 110px
   :height: 22px
   :alt: Conda version
   :target: https://anaconda.org/martinpdes/rosettax

.. |mps-conda-downloads| image:: https://img.shields.io/conda/dn/martinpdes/rosettax?style=flat&labelColor=282D35&logoColor=white&label=Total+downloads&logo=simpleanalytics&color=286A50
   :width: 165px
   :height: 22px
   :alt: Total Conda downloads
   :target: https://anaconda.org/martinpdes/rosettax

.. |mps-conda-release| image:: https://img.shields.io/badge/dynamic/xml?url=https%3A%2F%2Fanaconda.org%2Fmartinpdes%2Frosettax%2Fbadges%2Flatest_release_date.svg&query=%28%2F%2F%2A%5Blocal-name%28%29%3D%27text%27%5D%29%5Blast%28%29%5D%2Ftext%28%29&style=flat&labelColor=282D35&logoColor=white&label=Released&logo=anaconda&color=286A50
   :width: 167px
   :height: 22px
   :alt: Latest Conda release date
   :target: https://anaconda.org/martinpdes/rosettax

.. |mps-zenodo| image:: https://img.shields.io/badge/DOI-10.5281%2Fzenodo.19846629-282D35?style=flat&labelColor=282D35&logoColor=white&label=DOI&logo=zenodo&color=505E70
   :height: 22px
   :alt: Cite RosettaX on Zenodo
   :target: https://doi.org/10.5281/zenodo.19846629
