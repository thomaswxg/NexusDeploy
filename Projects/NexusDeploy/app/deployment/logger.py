from app.database.db import SessionLocal

from app.deployment.model import DeploymentLog



def add_log(
        task_id,
        message,
        level="INFO"
):

    db = SessionLocal()

    try:

        log = DeploymentLog(

            task_id=task_id,

            level=level,

            message=message

        )


        db.add(log)

        db.commit()

        db.refresh(log)


        return log


    finally:

        db.close()





def get_logs(task_id):

    db = SessionLocal()

    try:

        logs = (

            db.query(DeploymentLog)

            .filter(
                DeploymentLog.task_id == task_id
            )

            .order_by(
                DeploymentLog.id
            )

            .all()

        )

        return logs


    finally:

        db.close()