from PySide6.QtCore import QObject, Signal

from concurrent.futures import ThreadPoolExecutor


from app.deployment.executor import execute_task



class DeploymentManager(QObject):


    task_update = Signal(
        int,
        str,
        int,
        str
    )


    def __init__(
            self,
            max_workers=20
    ):

        super().__init__()


        self.pool = ThreadPoolExecutor(

            max_workers=max_workers

        )



    def submit_tasks(
            self,
            task_ids
    ):


        futures=[]


        for task_id in task_ids:


            future = self.pool.submit(

                self.run_task,

                task_id

            )


            futures.append(
                future
            )


        return futures




    def run_task(
            self,
            task_id
    ):


        self.task_update.emit(

            task_id,

            "running",

            0,

            "开始执行任务"

        )


        result = execute_task(
            task_id
        )


        if result:


            self.task_update.emit(

                task_id,

                "success",

                100,

                "部署成功"

            )


        else:


            self.task_update.emit(

                task_id,

                "failed",

                0,

                "部署失败"

            )




    def shutdown(self):


        self.pool.shutdown()