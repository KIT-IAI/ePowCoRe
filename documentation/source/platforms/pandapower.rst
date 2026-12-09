pandapower
==========

From the `pandapower homepage <https://www.pandapower.org/>`_:
    An easy to use open source tool for power system modeling, analysis and optimization with a high degree of automation.

GDF → pandapower
----------------

Currently, the tests for this export are not passing, meaning that loadflow data in comparison to PowerFactory deviates by more than 5%.


Geographic Coordinates
----------------------

GDF stores geographic coordinates in WGS 84 (EPSG:4326)
using the (latitude, longitude) order.

Pandapower uses the (longitude, latitude) order for
WGS 84 geographic coordinates.

During import and export, the coordinate order is
converted accordingly.

Geographic coordinate import must be explicitly enabled
when the source coordinates are known to use WGS 84:

.. code-block:: python

   converter = PandapowerConverter(
       geodata_is_wgs84=True
   )

By default, coordinates are not imported because
pandapower networks may contain schematic coordinates
or coordinates with an unknown reference system.

Projected coordinates must be transformed to WGS 84
before importing.

Missing geographic coordinates are represented by None.