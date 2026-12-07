RosettaX documentation
======================

.. image:: _static/logo.svg
   :alt: RosettaX
   :align: center
   :width: 420px
   :class: only-light

.. image:: _static/logo-dark.svg
   :alt: RosettaX
   :align: center
   :width: 420px
   :class: only-dark

.. container:: rx-hero

    Calibrate exported FCS data for fluorescence and scattering workflows
    and reapply saved calibrations to experimental files.
    This reference focuses on practical workflow guidance and the modeling
    details behind each output.

    | **Date**: |today|
    | **Version**: |version|


Choose your path
----------------

.. container:: rx-card-grid

    .. container:: rx-card

        **First run and setup**

        Start here if you are configuring RosettaX for the first time or walking
        through the interface.

        - :doc:`quickstart`
        - :doc:`interface`
        - :doc:`troubleshooting`

    .. container:: rx-card

        **Calibration workflows**

        Follow the complete workflow sequence for fluorescence, scattering, peak
        identification, and apply-calibration steps.

        - :doc:`workflows/index`
        - :doc:`workflows/fluorescence`
        - :doc:`workflows/scattering`
        - :doc:`workflows/peak_identification`
        - :doc:`workflows/apply`
        - :doc:`validation`

    .. container:: rx-card

        **Modeling and internals**

        Use these pages when you want the theory, assumptions, and implementation
        references behind the calculations and generated reports.

        - :doc:`theory`
        - :doc:`references`
        - :doc:`reports`
        - :doc:`code`

    .. container:: rx-card

        **Worked examples**

        Run small, inspectable examples that use the same fitting functions as
        the application. They are a good companion to a first calibration run.

        - :doc:`gallery/index`


Recommended reading order
-------------------------

If you want the technical picture first, read these pages in order:

#. :doc:`theory`
#. :doc:`workflows/index`
#. :doc:`references`
#. :doc:`reports`


Full documentation map
----------------------

.. toctree::
    :maxdepth: 2
    :hidden:

    Start <quickstart>
    Guide <interface>
    Validation <validation>
    Theory <theory>
    API <code>
    Resources <resources>
    Privacy policy <privacy>
