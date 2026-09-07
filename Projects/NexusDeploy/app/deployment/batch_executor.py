from concurrent.futures import ThreadPoolExecutor, as_completed

from app.deployment.executor import execute_task



def execute_batch_tasks(
        task_ids,
        max_workers=5
):
    """
    批量执行部署任务

    task_ids:
        [83,84,85]

    max_workers:
        最大并发数量
    """


    results = {}


    with ThreadPoolExecutor(
        max_workers=max_workers
    ) as executor:


        futures = {}


        for task_id in task_ids:

            future = executor.submit(
                execute_task,
                task_id
            )

            futures[future] = task_id



        for future in as_completed(futures):

            task_id = futures[future]


            try:

                result = future.result()

                results[task_id] = result


            except Exception as e:

                results[task_id] = False



    return results