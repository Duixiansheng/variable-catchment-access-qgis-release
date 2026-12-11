"""Processing interface for variable catchment accessibility."""

from qgis.PyQt.QtCore import QMetaType
from qgis.core import (
    Qgis, QgsFeature, QgsFeatureRequest, QgsFeatureSink, QgsField, QgsFields,
    QgsProcessing, QgsProcessingAlgorithm, QgsProcessingException,
    QgsProcessingParameterFeatureSink, QgsProcessingParameterFeatureSource,
    QgsProcessingParameterField, QgsProcessingParameterNumber,
    QgsProcessingProvider, QgsVariantUtils,
)

from .v2sfca import calculate


TABLES = (
    ("DEMAND", "Demand locations", (
        ("DEMAND_ID", "Demand ID field", "demand_id", False),
        ("POPULATION", "Population field", "population", True),
    )),
    ("SUPPLY", "Supply locations", (
        ("SUPPLY_ID", "Supply ID field", "supply_id", False),
        ("CAPACITY", "Supply capacity field", "capacity", True),
    )),
    ("OD", "Origin–destination travel times", (
        ("OD_DEMAND", "OD demand ID field", "demand_id", False),
        ("OD_SUPPLY", "OD supply ID field", "supply_id", False),
        ("TRAVEL_TIME", "OD travel time field (minutes)", "minutes", True),
    )),
)

OPTIONS = (
    ("BP", "Base population threshold", 500000.0, 0.000001, False, "population_threshold"),
    ("PPR", "Supply-to-population ratio threshold", 1 / 3500, 0.0, False, "ratio_threshold"),
    ("START", "Initial catchment time (minutes)", 10, 0, True, "start"),
    ("STEP", "Catchment time increment (minutes)", 2, 1, True, "step"),
    ("CAP", "Maximum catchment time (minutes)", 90, 0, True, "cap"),
    ("BETA", "Distance decay parameter", 1.15, 0.0, False, "beta"),
)


def identifier(value):
    if QgsVariantUtils.isNull(value) or not str(value).strip():
        raise ValueError("Location IDs must be nonempty")
    return str(value).strip()


class VariableCatchment(QgsProcessingAlgorithm):
    def name(self):
        return "v2sfca"

    def displayName(self):
        return "Variable two-step floating catchment areas"

    def group(self):
        return "Spatial accessibility"

    def groupId(self):
        return "accessibility"

    def createInstance(self):
        return VariableCatchment()

    def shortHelpString(self):
        return (
            "Calculate adaptive catchment times and accessibility from demand, supply and OD tables. "
            "Use one row per location and one row per reachable demand–supply pair. "
            "All travel times are demand-to-supply minutes. Omitted OD pairs are unreachable. "
            "The output contains separate supply and demand rows. Join each role to its corresponding input by ID."
        )

    def initAlgorithm(self, config=None):
        for key, label, fields in TABLES:
            self.addParameter(QgsProcessingParameterFeatureSource(key, label, [QgsProcessing.TypeVector]))
            for field, description, default, numeric in fields:
                field_type = QgsProcessingParameterField.Numeric if numeric else QgsProcessingParameterField.Any
                self.addParameter(QgsProcessingParameterField(field, description, default, key, field_type))
        for key, label, default, minimum, integer, _ in OPTIONS:
            kind = QgsProcessingParameterNumber.Integer if integer else QgsProcessingParameterNumber.Double
            self.addParameter(QgsProcessingParameterNumber(key, label, kind, default, minValue=minimum))
        self.addParameter(QgsProcessingParameterFeatureSink("OUTPUT", "Catchment results", QgsProcessing.TypeVector))

    def _read_rows(self, key, parameters, context, feedback):
        source = self.parameterAsSource(parameters, key, context)
        if source is None:
            raise QgsProcessingException(self.invalidSourceError(parameters, key))
        specification = next(fields for name, _, fields in TABLES if name == key)
        fields = [self.parameterAsString(parameters, name, context) for name, *_ in specification]
        if any(source.fields().lookupField(name) < 0 for name in fields):
            raise QgsProcessingException(f"{key}: select valid fields")
        request = QgsFeatureRequest().setFlags(QgsFeatureRequest.NoGeometry)
        request.setSubsetOfAttributes(fields, source.fields())
        for feature in source.getFeatures(request):
            if feedback.isCanceled():
                return
            try:
                yield tuple(float(feature[field]) if spec[3] else identifier(feature[field])
                            for field, spec in zip(fields, specification))
            except (TypeError, ValueError) as error:
                raise QgsProcessingException(f"{key} feature {feature.id()}: {error}") from error

    def _locations(self, key, parameters, context, feedback):
        values = {}
        for location, number in self._read_rows(key, parameters, context, feedback):
            if location in values:
                raise QgsProcessingException(f"{key}: duplicate location ID {location!r}")
            values[location] = number
        return values

    def processAlgorithm(self, parameters, context, feedback):
        demand = self._locations("DEMAND", parameters, context, feedback)
        supply = self._locations("SUPPLY", parameters, context, feedback)
        if feedback.isCanceled():
            return {}
        if not demand or not supply:
            raise QgsProcessingException("Demand and supply tables must both contain at least one location")
        settings = {
            argument: (self.parameterAsInt if integer else self.parameterAsDouble)(parameters, key, context)
            for key, _, _, _, integer, argument in OPTIONS
        }
        try:
            providers, scores = calculate(
                demand, supply, self._read_rows("OD", parameters, context, feedback), **settings
            )
        except ValueError as error:
            raise QgsProcessingException(str(error)) from error
        if feedback.isCanceled():
            return {}

        fields = QgsFields()
        for name, kind in (
            ("role", QMetaType.QString), ("location_id", QMetaType.QString),
            ("catchment_min", QMetaType.Double), ("threshold_met", QMetaType.Bool),
            ("score", QMetaType.Double),
        ):
            fields.append(QgsField(name, kind))
        sink, path = self.parameterAsSink(parameters, "OUTPUT", context, fields, Qgis.WkbType.NoGeometry)
        if sink is None:
            raise QgsProcessingException(self.invalidSinkError(parameters, "OUTPUT"))
        for role, results in (("supply", providers), ("demand", scores)):
            for location, result in results.items():
                feature = QgsFeature(fields)
                feature.setAttributes([role, location, result.minutes, result.threshold_met, result.value])
                if not sink.addFeature(feature, QgsFeatureSink.FastInsert):
                    raise QgsProcessingException(self.writeFeatureError(sink, parameters, "OUTPUT"))
        sink.finalize()
        return {"OUTPUT": path}


class AccessProvider(QgsProcessingProvider):
    def id(self):
        return "variablecatchment"

    def name(self):
        return "Variable Catchment Access"

    def loadAlgorithms(self):
        self.addAlgorithm(VariableCatchment())
