Conversion Implementation Guide
===============================

This guide explains how to add a conversion between a new platform and the Generic Data Format (GDF).
Implement the platform-to-GDF import and the GDF-to-platform export independently so that other supported platforms can reuse the new conversion through the GDF.

For the GDF data model, connectors, subsystems and default values, see :doc:`concepts`.
Existing platform implementations are described in :doc:`platforms`.

Step 1: Create a platform module
--------------------------------

Identify the external API or file format, supported components, connection representation, units and model metadata.
Decide whether import, export or both directions are supported.
Start with a minimal network before adding more component types.

A possible directory structure is::

   epowcore/
       example/
           __init__.py
           example_converter.py
           example_model.py          # only if a wrapper is needed
           to_gdf/
               __init__.py
               example_importer.py
           from_gdf/
               __init__.py
               example_exporter.py

This layout is a recommendation, not a requirement.
Larger converters can split component-specific mappings into additional modules.
Small converters may use functions instead of separate helper classes.

Step 2: Choose the Model type
-----------------------------

The ``Model`` type parameter of ``ConverterBase[Model]`` represents the external model (or an identifier or description of it).
It is the type accepted by ``to_gdf()`` and returned by ``from_gdf()``.
The GDF side is always represented by ``CoreModel``.

Use a native model type when the external library already provides an object that contains the information needed for conversion.
PyPSA is an example of this approach: the exporter produces a native network.
For a new converter using PyPSA networks, the concrete model type would be ``pypsa.Network``.
The current PyPSA converter implements export only; it is not an example of an implemented import.
Use a concrete class rather than a module as the type argument when defining a new converter.

Use a wrapper type when a native model object is unavailable or does not contain all information needed to identify or convert the model.
A wrapper can hold a project name, file path, study case, model metadata or a native object with additional context.
Avoid duplicating information already available from the native model unless there is a specific reason.

PowerFactory uses ``PFModel`` as its model type.
The current wrapper is conceptually equivalent to the following definition:

.. code-block:: python

   from dataclasses import dataclass

   @dataclass
   class PFModel:
       project_name: str
       study_case_name: str | None = None
       model_version: str = ""

``PowerFactoryConverter`` uses this description to locate the project and study case through the PowerFactory API.
The application connection itself is stored on the converter and passed to the extraction and export helpers.
The study case may be optional in the wrapper even if a particular operation requires it.

The choice of ``Model`` does not change the conversion lifecycle.
Use the same model type consistently in the converter's method signatures.

Step 3: Subclass ConverterBase
------------------------------

Import ``ConverterBase`` from ``epowcore.generic.converter_base`` and specialize it with the chosen external model type.
Implement ``_import()`` and ``_export()`` for the supported directions.
A converter that supports only one direction should explicitly raise ``NotImplementedError`` in the unsupported hook; do not return the exception class or an exception object.

The public methods manage the conversion lifecycle::

   to_gdf(model)
       -> _pre_import(model)
       -> _import(model)
       -> _post_import(core_model)
       -> return core_model

   from_gdf(core_model, name)
       -> copy the CoreModel
       -> _pre_export(core_model, name)
       -> _export(core_model, name)
       -> _post_export(model, name)
       -> return model

Methods to implement
^^^^^^^^^^^^^^^^^^^^

* ``_import(self, model: Model) -> CoreModel``: Map external components and connections to a GDF model.
* ``_export(self, core_model: CoreModel, name: str) -> Model``: Create the external model from the prepared GDF model.

These methods are marked with ``@abstractmethod`` in ``ConverterBase``.
Implement the appropriate conversion hooks rather than relying on runtime abstract-class enforcement.

Optional methods to override
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

* ``__init__()``: Initialize converter options or external API resources.
  Call ``super().__init__(debug=debug)`` to preserve the base debug setting.
* ``_pre_import(self, model: Model) -> Model``: Prepare and return the input model.
  Import does not automatically copy the external model, so avoid unintended modifications.
* ``_post_import(self, core_model: CoreModel) -> None``: Modify the imported GDF model in place if necessary.
  Its return value is not used.
* ``_pre_export(self, core_model: CoreModel, name: str) -> CoreModel``: Prepare and return the copied GDF model, for example by flattening subsystems or replacing unsupported components.
* ``_post_export(self, model: Model, name: str) -> Model``: Finalize the external model and return it, for example after optional validation.

Methods to keep unchanged in most cases
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Use the inherited ``to_gdf(model, log_path=None)`` and ``from_gdf(core_model, name, log_path=None)`` methods.
They coordinate the hooks, manage conversion logging and provide debug visualization.
The export method also creates a deep copy of the original ``CoreModel``.
Reimplementing these public methods can bypass this functionality.

If platform-specific setup is necessary before the lifecycle begins, a public method may be overridden, but delegate to the corresponding ``super()`` method and preserve its arguments and return value.
For example, ``PandapowerConverter.from_gdf()`` selects the default configuration platform before calling ``super().from_gdf(core_model, name, log_path)``.

Step 4: Structure the importer and exporter
-------------------------------------------

Keep the converter responsible for orchestration.
Put the actual mapping logic in separate importer and exporter classes when conversion requires shared state.
Existing examples include ``PowerFactoryExtractor``, ``PowerFactoryExporter`` and ``PyPSAExporter``.
The term extractor is used for some existing importer implementations.

An importer generally performs the following operations:

#. Read model metadata, including base frequency and base MVA if available.
#. Create a ``CoreModel`` and map external components to GDF components.
#. Assign unique component UIDs and store a mapping from external identifiers to GDF components.
#. Create connections once their endpoint components are available.
#. Return the completed ``CoreModel``.

An exporter generally performs the following operations:

#. Create or initialize the target model.
#. Convert components in dependency order, for example buses before branches.
#. Store mappings from GDF UIDs to external identifiers or objects.
#. Connect components using the correct terminals and connector names.
#. Return the resulting native model or wrapper.

Keep state such as ID mappings, the current source model, target model and intermediate data on a helper instance.
Create a fresh helper for each conversion so that repeated calls do not accidentally reuse previous model state.
Long-lived API connections or user-selected options may remain on the converter.
Avoid mutable class-level mappings and hidden global state.

Step 5: Implement a minimal conversion
--------------------------------------

The following illustrative example converts a small external model containing only buses.
It uses a wrapper dataclass and separate stateful helper classes.
The example uses the existing GDF Bus and CoreModel interfaces; it is not an existing platform implementation.
Place the classes in separate modules as needed when developing a real converter.

.. code-block:: python

   from dataclasses import dataclass, field

   from epowcore.gdf.bus import Bus, LFBusType
   from epowcore.gdf.core_model import CoreModel
   from epowcore.generic.converter_base import ConverterBase
   from epowcore.generic.logger import Logger


   @dataclass
   class ExampleBus:
       identifier: int
       name: str
       voltage_kv: float
       lf_bus_type: LFBusType


   @dataclass
   class ExampleModel:
       name: str
       frequency: float
       buses: list[ExampleBus] = field(default_factory=list)


   class ExampleImporter:
       def __init__(self, model: ExampleModel) -> None:
           self.model = model
           self.core_model = CoreModel(
               base_frequency=model.frequency, name=model.name
           )
           self.bus_mapping: dict[int, Bus] = {}

       def convert(self) -> CoreModel:
           Logger.log_to_selected("Starting Example import")
           for source_bus in self.model.buses:
               if source_bus.identifier in self.bus_mapping:
                   Logger.log_to_selected(
                       f"Duplicate external bus identifier: {source_bus.identifier}"
                   )
                   raise ValueError("Duplicate external bus identifier")
               bus = Bus(
                   uid=self.core_model.get_valid_id(),
                   name=source_bus.name,
                   nominal_voltage=source_bus.voltage_kv,
                   lf_bus_type=source_bus.lf_bus_type,
               )
               self.core_model.add_component(bus)
               self.bus_mapping[source_bus.identifier] = bus
           Logger.log_to_selected(
               f"Imported {len(self.bus_mapping)} buses"
           )
           return self.core_model


   class ExampleExporter:
       def __init__(self, core_model: CoreModel, name: str) -> None:
           self.core_model = core_model
           self.model = ExampleModel(name, core_model.base_frequency)
           self.bus_mapping: dict[int, ExampleBus] = {}

       def convert(self) -> ExampleModel:
           Logger.log_to_selected("Starting Example export")
           if len(self.core_model.graph.edges):
               Logger.log_to_selected("Cannot export: connections are not supported")
               raise NotImplementedError("Connections are not supported")
           for component in self.core_model.component_list():
               if not isinstance(component, Bus):
                   Logger.log_to_selected(
                       f"Cannot export component {component.uid}: "
                       f"unsupported type {type(component).__name__}"
                   )
                   raise NotImplementedError(
                       f"Unsupported component: {type(component).__name__}"
                   )
               bus = ExampleBus(
                   identifier=component.uid,
                   name=component.name,
                   voltage_kv=component.nominal_voltage,
                   lf_bus_type=component.lf_bus_type,
               )
               self.model.buses.append(bus)
               self.bus_mapping[component.uid] = bus
           Logger.log_to_selected(
               f"Exported {len(self.bus_mapping)} buses"
           )
           return self.model


   class ExampleConverter(ConverterBase[ExampleModel]):
       def _import(self, model: ExampleModel) -> CoreModel:
           return ExampleImporter(model).convert()

       def _export(
           self, core_model: CoreModel, name: str
       ) -> ExampleModel:
           return ExampleExporter(core_model, name).convert()

Use the public methods to execute the conversion:

.. code-block:: python

   source = ExampleModel(
       name="Example Grid",
       frequency=50.0,
       buses=[ExampleBus(1, "Bus A", 20.0, LFBusType.PQ)],
   )

   converter = ExampleConverter()
   gdf = converter.to_gdf(source)
   result = converter.from_gdf(gdf, "Converted Grid")

This example does not model branches or connections.
The next step explains how to extend it to connected components.

Step 6: Add components and connections
--------------------------------------

Use ``CoreModel.add_component()`` to add GDF components and ``CoreModel.add_connection()`` to connect them.
Use the component's declared ``connector_names`` for terminal-specific connections.
For example, after creating and adding a transmission line and its two buses, connect them as follows:

.. code-block:: python

   core_model.add_connection(tline, from_bus, "A", "")
   core_model.add_connection(tline, to_bus, "B", "")

During export, the buses connected to the line can be retrieved by their connector names:

.. code-block:: python

   from_buses = core_model.get_neighbors(tline, connector="A")
   to_buses = core_model.get_neighbors(tline, connector="B")

Check that the required endpoints exist before creating the external line.
Use the exporter's UID mapping to find the corresponding target objects.
Do not rely solely on component names as identifiers, since names may not be unique.
Keep UIDs unique throughout the model, including subsystems.
Avoid modifying hash-relevant fields of components already in the graph.

Refer to the connectors and subsystems sections of :doc:`concepts` for the connection representation and hierarchical models.

Step 7: Handle platform differences and defaults
------------------------------------------------

Check units, enum mappings, metadata, geographic data and electrical parameters in both directions.
Preserve available information and use ``None`` for unavailable optional GDF fields rather than inventing values.
Do not confuse geographic coordinates with schematic drawing positions.

Use ``Component.get_fb()`` or an appropriate component-specific fallback method when the target requires a missing value.
See :doc:`configuration` and the default values section of :doc:`concepts`.
Keep fallback usage visible through conversion logging.

Use ``_pre_export()`` for structural adaptations required by the target.
For example, the existing PyPSA converter flattens subsystems and replaces selected unsupported components before export.
Only perform replacements whose assumptions and limitations are understood.
Report unsupported components or missing connections clearly instead of silently dropping them.

Use ``_post_export()`` for target-specific finalization or optional checks.
The pandapower converter, for example, optionally runs a plausibility check on the exported network in this hook and returns the model.

Step 8: Make the conversion transparent through logging
-------------------------------------------------------

Conversion logging is a central part of ePowCoRe's transparency: users should be able to understand what happened to their model and why.
Use the existing ``Logger`` class rather than creating a separate logging mechanism for each platform.
The inherited ``to_gdf()`` and ``from_gdf()`` methods create and manage a conversion log when ``log_path`` is supplied.
The log is saved when the conversion completes normally.
When no log path is supplied, the base class disables logging during import and enables it during export only in debug mode.
See the logging section of :doc:`concepts` for the existing logging infrastructure.

Log the start and completion of major conversion stages, the number of successfully converted components, and decisions that affect the resulting model.
Include the component UID or another useful identifier and the reason when a component or connection cannot be converted.
Report any structural replacement, approximation or information loss so that users can assess the result.
If conversion must stop, raise an appropriate exception instead of treating a log message as a substitute for error handling.

The minimal converter in Step 5 demonstrates this pattern by logging the start of conversion and the number of successfully converted buses.
For example, an exporter can use the following pattern when an endpoint is missing:

.. code-block:: python

   from epowcore.generic.logger import Logger

   def check_line_endpoints(tline, from_bus, to_bus):
       if from_bus is None or to_bus is None:
           Logger.log_to_selected(
               f"Cannot convert line {tline.uid}: connected bus missing"
           )
           raise ValueError(f"Missing endpoint for line {tline.uid}")

For missing optional values, ``Component.get_fb()`` and ``Component.get_default()`` already log fallback usage by default.
When implementing custom fallback calculations, log the reason and the value used if that information is not already recorded by the existing helper methods.
Do not silently replace unavailable information or suppress fallback logging without a reason.

Enable logging through the public converter interface, for example with the minimal converter from Step 5:

.. code-block:: python

   gdf = converter.to_gdf(source, log_path="import.log")
   result = converter.from_gdf(
       gdf, "Converted Grid", log_path="export.log"
   )

Use a writable path and inspect the resulting logs as part of conversion testing.
The converter's ``debug`` option is not a replacement for explicitly requesting a saved log.

Step 9: Test and document the converter
---------------------------------------

Add tests for the supported conversion directions.
Start with a minimal model, then extend the tests to connected components and realistic models.
For the example above, a basic round-trip test is:

.. code-block:: python

   def test_example_roundtrip():
       source = ExampleModel(
           "Grid", 50.0, [ExampleBus(7, "Bus A", 20.0, LFBusType.PQ)]
       )
       converter = ExampleConverter()
       core_model = converter.to_gdf(source)
       result = converter.from_gdf(core_model, "Roundtrip")

       assert len(result.buses) == 1
       assert result.buses[0].name == "Bus A"
       assert result.buses[0].voltage_kv == 20.0
       assert result.buses[0].lf_bus_type == LFBusType.PQ
       assert result.frequency == 50.0
       assert result.name == "Roundtrip"

External identifiers may change during conversion, so compare the properties and topology that the converter promises to preserve.

Also test:

* Required component parameters, unit conversions and metadata.
* Connector and terminal mappings, missing endpoints and unsupported types.
* Optional values and configured defaults.
* Conversion logs for fallbacks, skipped or unsupported components, and other relevant conversion decisions.
* Repeated conversion calls without stale helper state.
* Preservation of the original GDF model during export.
* Load-flow results where the platform supports comparable calculations.

Use mock objects for isolated API-dependent tests and real platform tests when the required software is available.
See :doc:`testing` for the repository's testing guidance.
Document platform dependencies, supported conversion directions, supported components and known limitations on the platform documentation page.

Implementation checklist
------------------------

* Choose a native model type or a wrapper and document the reason.
* Implement the supported conversion hooks and explicitly reject unsupported directions.
* Preserve the base conversion lifecycle and initialize the base class when providing a custom constructor.
* Keep per-conversion state and mappings in importer/exporter helpers where useful.
* Handle components, connections, units, defaults and unsupported features.
* Log conversion progress, defaults, replacements, failures and information loss using the existing logging infrastructure.
* Add tests and register the platform documentation in the relevant documentation navigation.
