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


def reset_tasks_for_retry(task_ids, include_interrupted=False):
    """Move failed or cancelled tasks back to the pending queue."""

    task_ids = [
        int(task_id)
        for task_id in task_ids
    ]
    if not task_ids:
        return 0

    retryable_statuses = ["failed", "cancelled"]
    if include_interrupted:
        retryable_statuses.extend(
            ["uploading", "installing", "verifying"]
        )

    db = SessionLocal()
    try:
        tasks = (
            db.query(DeploymentTask)
            .filter(
                DeploymentTask.id.in_(task_ids),
                DeploymentTask.status.in_(retryable_statuses),
            )
            .all()
        )
        for task in tasks:
            task.status = "pending"
            task.progress = 0
            task.current_step = "等待重新执行"
            task.message = "用户请求重试"

        db.commit()
        return len(tasks)
    except Exception:
        db.rollback()
        raise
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
