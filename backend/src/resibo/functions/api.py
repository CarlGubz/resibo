"""Lambda 1, "api". Trigger: a web request, through API Gateway.

Azure counterpart: an HTTP trigger, using func.AsgiFunctionApp(app=app).
"""

from mangum import Mangum

from resibo.api import app

# Mangum translates between API Gateway's event format and FastAPI.
handler = Mangum(app, lifespan="off")
