Concepts of the Generic Data Format
===================================

The Generic Data Format (GDF) format is the import and export target for the Generic Model Converter.
It is fully serializable to JSON and can represent the model blocks and their (named) connections.

Core model
--------------

The ``CoreModel`` class defines the energy system model in the GDF. It contains metadata, the components of the system and their relations to each other.
The core of this model representation is based on a `NetworkX <https://networkx.org/>`_ graph, which is serialized to JSON.

The **nodes** of this graph are component objects such as loads, buses or generators.
Subsystems are represented with the subsystem component that contain their own graph with internal components.

The **edges** represent the connections between the components.
The data field is used to map a string representation of the uid of a component to the name of the **connector** it is attached to.
This differentiation of connections is required for components that offer multiple connection points, such as transformers or transmission lines.

Connectors
^^^^^^^^^^

Looking at the following example, where a two-winding transformer is connected to two buses, "KL1" and "KL2".

.. image:: img/minimal-example.png
  :alt: A minimal example for a power system.

In order to determine which bus is connected to which side of the transformer, the connector names need to be specified in the edge data.
The ``TwoWindingTransformer`` class defines two ``connector_names``: "HV" and "LV".
The edges connecting the transformer to the buses are defined as follows:

.. code-block:: python

   [
      (
         TwoWindingTransformer(uid=4, name='2-Winding Transformer', ...), 
         Bus(uid=0, name='KL1', ...), 
         {'4': ['LV']}  # the edge data with the connector name
      ), 
      (
         TwoWindingTransformer(uid=4, name='2-Winding Transformer', ...), 
         Bus(uid=1, name='KL2', ...), 
         {'4': ['HV']}  # the edge data with the connector name
      )
   ]

Each edge contains a dictionary that maps the ``uid`` of the relevant component to the connectors involved.
In this example, the buses don't distinguish between connections. Thus, only the connector names of the transformer are included in the dictionary.

This approach also allows multiple connections between two components with a single edge.
In this case, the connector names are matched based on their position in the lists:

.. code-block:: python

   {
      '0': ['Out', 'In'],
      '1': ['In', 'Out']
   }

In this example, the two components each define an input and output connector.
The edge data maps the output of component ``0`` to the input of component ``1`` and vice versa.

Components
----------

Most of the GDF components are based on their PowerFactory counterparts. The base component has the following fields:

* :code:`uid`: The unique identifier of the component (integer).
* :code:`name`: The name of the component.
* :code:`coords` (optional): Geographic coordinates in WGS 84
  (EPSG:4326), stored as (latitude, longitude) in decimal degrees.
  A tuple represents a point, a list of tuples represents a route,
  and ``None`` indicates unavailable coordinates.
* :code:`connector_names`: The expected names for the connectors of the component. Not set for all components.

The ``CoreModel`` class expects the uid to be positive and unique in the entire model -- including subsystems.
The uid of a component is used to identify the component in the data field of the edges.

The use of NetworkX for the main core model requires that components must be hashable.
Since the components are implemented as dataclasses, they need to have ``unsafe_hash=True`` or a custom hash function to be defined.
As noted in `Python dataclass <https://docs.python.org/3/library/dataclasses.html>`_, this requires the class to be functionally immutable.
As of now, this immutability is not enforced. However, Components are usually created, removed or replaced -- not mutated.

Coordinate Handling
^^^^^^^^^^^^^^^^^^^

The GDF uses the WGS 84 geographic coordinate reference system
(`EPSG:4326 <https://epsg.io/4326>`_).

All geographic coordinates are stored in decimal degrees using
the following order:

.. code-block:: python

   (latitude, longitude)

Latitude ranges from -90 to +90 degrees, and longitude ranges
from -180 to +180 degrees.

A single geographic point is represented by a tuple:

.. code-block:: python

   coords = (49.0069, 8.4037)

A geographic route, such as a transmission line, is represented
by a list of coordinate tuples:

.. code-block:: python

   coords = [
       (49.0069, 8.4037),
       (49.0075, 8.4050),
       (49.0080, 8.4060),
   ]

If geographic coordinates are unavailable, ``None`` is used.

Importers must ensure that geographic coordinates follow the
GDF coordinate reference system and coordinate order.

Exporters must convert the GDF coordinates to the coordinate
order and reference system required by the target platform.

Coordinates from other reference systems must be transformed
to EPSG:4326 before being stored in the GDF.

Schematic positions and artificial plotting coordinates must
not be interpreted as geographic coordinates.

Platform-specific coordinate handling
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

* **PowerFactory:** Geographic point coordinates are represented
  using the ``GPSlat`` and ``GPSlon`` attributes.
  Line routes are represented using ``GPScoords``.
  The importer assumes that geographic coordinates are already
  in WGS 84 (EPSG:4326). No CRS transformation is performed.
* **pandapower:** WGS 84 geographic coordinates use the
  (longitude, latitude) order and require coordinate reordering.
* **PyPSA:** For WGS 84 geographic coordinates, x represents
  longitude and y represents latitude.
* **GeoJSON:** Geographic coordinates use the
  (longitude, latitude) order.
* **JMDL:** Geographic center coordinates use the
  (latitude, longitude, altitude) order. Altitude is not stored
  in the GDF.

Default Values
^^^^^^^^^^^^^^

Dealing with many different data formats and modeling approaches, means that the same conceptual model,
such as a transmission line, can be defined by vastly different underlying mathematical models with different parameter sets.
This circumstance requires the generic component models to be flexible enough to incorporate the relevant details for as many platforms as possible
but also not require all details, since some platforms might not provide the information required by others.

To solve this issue, component classes can define their attributes as optional by allowing ``None`` values.
When importing data from a platform that does not provide a value for such an attribute, it stays as ``None``.
During the export process, these empty attributes can be filled with default values.

The base ``Component`` class defines the ``get_fb`` method for this case.
It returns the actual value if it is set and retrieves a default value as a fallback.
In other cases, missing values might be calculated based on existing values in other attributes.

Let's illustrate this with the ``TLine`` class that models a transmission line.
This class contains an ``angle_min`` attribute that is only used by JMDL and is thus ``None`` when importing data from any other platform.

In the JMDL export, we use 

.. code-block:: python

   tline.get_fb("angle_min")

instead of accessing the attribute directly in order to ensure that it is filled with a sensible default in case the attribute is ``None``.
Furthermore, JMDL requires different ratings for long-term and short-term line loading.
Unfortunately, many other platforms only provide a single value for transmission line ratings.
In this case, it doesn't make much sense to provide a fixed default value, since the short-term rating might depend on a given long-term rating.
Thus, the ``TLine`` class defines custom fallback methods for these rating values, e.g. ``rating_short_term_fb()``.
This method takes the mandatory ``rating`` value and multiplies it with a defined factor to obtain a fallback for the short-term rating.

Default values and values used for fallback calculation can be customized using configuration files (see :doc:`configuration`).
These can be either defined globally or per target platform to enable setting defaults that match the requirements of the various platforms.

.. note:: 
   The usage of default values should always be logged in order to make the conversion process as transparent as possible.
   ``Component.get_fb`` and ``Component.get_default`` log automatically by default.
   However, logging might need to be implemented manually when creating custom fallback methods.

Subsystems
----------

``Subsystem`` components are created from an existing core model with the :code:`Subsystem.from_components` method.
This method takes a list of components and creates a new ``Subsystem`` component with the listed components as their own graph within this subsytem.
The edges are then added to the graph of the subsystem component.

Connections between the components inside the subsystem and outside the subsystem are represented by a :code:`Port` component.
A ``Port`` component represents exactly one *real* component by settings the :code:`connection_component` field to the uid of the component it represents.
The figures below illustrate this mechanism:

.. image:: img/subsystemsNports.png
  :alt: A minimal example for the subsystem and port implementation.

**Figure A** shows the base case without any subsystems. The components are identified via their uid and the yellow boxes show the edge data for the corresponding connections.

**Figure B** shows the result of creating a new subsystem with the LV Bus component:
In addition to the ``Subsystem`` component, a ``Port`` component is created in this subsystem referencing the transformer (``connection_component=2``) outside the subsystem.
The edge data remains largely unchanged, only replacing the original uids with the uids of the newly created components.

**Figure C** shows the result of creating a new subsystem containing both buses:
The transformer is still represented by only one ``Port`` and inside the subsystem, the edges stay largely the same.
However, since only one edge between two components is allowed, **the two edges between the transformer and the buses are merged into one edge** between the transformer and the subsystem.
This is achieved by concatenating the connector names defined in the original edges.

**Figure D** shows the result of creating a new subsystem with the transformer:
Each bus is represented by a separate ``Port`` component. Otherwise, this is analogous to the case in Figure B.

.. toctree::
   :maxdepth: 1
   :glob:

   concepts/group_subsystem_rules


.. include:: concepts/logger.rst


ConverterBase
-------------

To make the converters to and from the generic format easier to implement, the :code:`ConverterBase` class provides some helper methods.
The ConverterBase class is an abstract class that provides a structure for the import and export process. The generic TypeVar :code:`Model` is used to represent the model core model that is used by format the converter is converting from/to.
This can be a reference like a name or the entire model, depending on the format and provided API.

Import
^^^^^^
* :code:`to_gdf(model: Model) -> CoreModel`: Entire process of converting the model to the generic data format. Has a default implementation of calling the :code:`_pre_import`, :code:`_import` and :code:`_post_import` methods.
* :code:`_pre_import(model: Model) -> Model`: Pre-processing of the model like replacing references with the actual objects. This is called before the import process is started and can be used to modify the model before it is converted.
* :code:`_import(model: Model) -> CoreModel`: Import process of the model. This is called after the pre-processing and should convert the model to the generic data format. Optimally, this is just a mapping from the model components to the generic data format components.
* :code:`_post_import(model: Model) -> Model`: Post processing of the model after the import process. This is called after the import process is finished and can be used to add additional components to the model or to modify the existing components.

Export
^^^^^^
* :code:`from_gdf(gdf: CoreModel) -> Model`: Entire process of converting the generic data format to the model. Has a default implementation of calling the :code:`_pre_export`, :code:`_export` and :code:`_post_export` methods.
* :code:`_pre_export(gdf: CoreModel) -> CoreModel`: Pre-processing of the generic data format like replacing references with the actual objects. This is called before the export process is started and can be used to modify the generic data format before it is converted.
* :code:`_export(gdf: CoreModel) -> Model`: Export process of the generic data format. This is called after the pre-processing and should convert the generic data format to the model. Optimally, this is just a mapping from the generic data format components to the model components.
* :code:`_post_export(gdf: CoreModel) -> CoreModel`: Post processing of the generic data format after the export process. This is called after the export process is finished and can be used to add additional components to the generic data format or to modify the existing components.


JSON Schema Validation
----------------------

GDF JSON files can be validated using JSON Schema Draft 2020-12.
The schema files are located in ``epowcore/gdf/schemas/``.

Available schemas:

* ``gdf.schema.json``: Complete GDF version 1 model.
* ``component.schema.json``: Common component attributes.
* ``connection.schema.json``: Connections and connector names.
* ``bus.schema.json``: Bus-specific attributes.
* ``tline.schema.json``: Transmission line attributes.
* ``port.schema.json``: Subsystem port attributes.

Nested subsystems are validated recursively.

Usage
^^^^^

Install the development dependencies before using the validation utility.

Validate a complete GDF JSON file:

.. code-block:: bash

   python -m epowcore.gdf.schema_validation tests/models/gdf/IEEE39_gdf.json

The complete GDF schema automatically validates components using their corresponding component schemas.
Individual component validation is not required when validating a complete GDF model.

Schema references are resolved locally without requiring internet access.

The validation utility returns exit code 0 for valid files and
exit code 1 for invalid files. Validation errors include the
location and description of the invalid data.

Limitations
^^^^^^^^^^^

* Only GDF version 1 is supported.
* Legacy files without a version attribute are rejected.
* Other component types are validated using the common component schema.
* Coordinate structure is validated, but not the coordinate reference system.
* Graph consistency, component reference integrity and electrical
  plausibility require additional application-level checks.
* Schema validation is optional and is not automatically executed
  during model conversion.
