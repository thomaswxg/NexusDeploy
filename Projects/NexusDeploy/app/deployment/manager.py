from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import as_completed


from app.deployment.executor import execute_task



class DeploymentManager:


    def __init__(
            self,
            max_workers=20
    ):


        self.pool = ThreadPoolExecutor(

            max_workers=max_workers

        )



    def submit_tasks(
            self,
            task_ids
    ):


        futures = []


        for task_id in task_ids:


            future = self.pool.submit(

                execute_task,

                task_id

            )


            futures.append(

                future

            )



        return futures





    def shutdown(self):


        self.pool.shutdown()