import os
from apscheduler.schedulers.background import BackgroundScheduler
from app.utils.scheduler import check_sla_and_escalate
from dotenv import load_dotenv


load_dotenv()  # ✅ loads .env
from app import create_app
app = create_app()
# print("API KEY:", os.getenv("OPENAI_API_KEY"))  # test
from apscheduler.schedulers.background import BackgroundScheduler
from app.utils.scheduler import check_sla_and_escalate


if __name__ == "__main__":
    app.run(debug=True)
