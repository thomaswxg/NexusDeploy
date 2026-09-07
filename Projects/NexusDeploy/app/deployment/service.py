from app.database.db import SessionLocal

from app.deployment.model import DeploymentTask




def create_task(data):

    db = SessionLocal()

    try:


        task = DeploymentTask(

            package_id=data["package_id"],

            device_id=data["device_id"],

            status=data.get(
                "status",
                "pending"
            ),

            target_path=data.get(
                "target_path"
            ),

            message=data.get(
                "message"
            )

        )


        db.add(task)

        db.commit()

        db.refresh(task)


        return task


    finally:

        db.close()





def get_tasks():

    db = SessionLocal()

    try:


        tasks = (

            db.query(DeploymentTask)

            .order_by(
                DeploymentTask.id
            )

            .all()

        )


        return tasks


    finally:

        db.close()





def get_task(task_id):

    db = SessionLocal()

    try:


        task = (

            db.query(DeploymentTask)

            .filter(
                DeploymentTask.id == task_id
            )

            .first()

        )


        return task


    finally:

        db.close()





def update_task_status(
        task_id,
        status,
        message=None
):


    db = SessionLocal()

    try:


        task = (

            db.query(DeploymentTask)

            .filter(
                DeploymentTask.id == task_id
            )

            .first()

        )


        if task is None:

            return False



        task.status = status


        if message:

            task.message = message



        db.commit()


        return True


    finally:

        db.close()





def delete_task(task_id):

    db = SessionLocal()

    try:


        task = (

            db.query(DeploymentTask)

            .filter(
                DeploymentTask.id == task_id
            )

            .first()

        )


        if task is None:

            return False



        db.delete(task)

        db.commit()


        return True


    finally:

        db.close()

def update_task_progress(
        task_id,
        progress,
        step
):


    db = SessionLocal()

    try:


        task = (
            db.query(DeploymentTask)
            .filter(
                DeploymentTask.id == task_id
            )
            .first()
        )


        if task:


            task.progress = progress

            task.current_step = step


            db.commit()


            return True


        return False


    finally:

        db.close()