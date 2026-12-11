def classFactory(iface):
    from qgis.core import QgsApplication
    from .processing_tool import AccessProvider

    class Plugin:
        def __init__(self):
            self.provider = AccessProvider()

        def initGui(self):
            QgsApplication.processingRegistry().addProvider(self.provider)

        def unload(self):
            QgsApplication.processingRegistry().removeProvider(self.provider)

    return Plugin()
