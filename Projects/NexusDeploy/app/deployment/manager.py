from PySide6.QtCore import QObject, Signal
from concurrent.futures import ThreadPoolExecutor
from app.devices.model import Device
from app.deployment.executor import (
    execute_task,
    request_task_stop,
    clear_task_stop,
    terminate_remote_pid,
)
from app.database.db import SessionLocal
from app.deployment.model import DeploymentTask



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
        print("========================================")
        print("DeploymentManager.submit_tasks() 被调用")
        print("task_ids =", task_ids)
        print("========================================")

        futures = []

        for task_id in task_ids:

            print("准备提交任务线程")
            print("task_id =", task_id)

            future = self.pool.submit(
                self.run_task,
                task_id
            )

            futures.append(
                future
            )

            print("任务线程已经提交")
            print("task_id =", task_id)

        print("所有任务线程提交完成")
        print("任务数量 =", len(futures))

        return futures

    def run_task(
            self,
            task_id
    ):

        print("========================================")
        print("DeploymentManager.run_task() 开始执行")
        print("task_id =", task_id)
        print("========================================")

        # ========================================================
        # 清除上一次可能残留的停止信号
        # ========================================================

        clear_task_stop(
            task_id
        )

        print("任务停止信号已经清除")
        print("task_id =", task_id)

        # ========================================================
        # 通知 GUI：任务开始运行
        # ========================================================

        self.task_update.emit(
            task_id,
            "running",
            0,
            "开始执行任务"
        )

        print("running 状态信号已经发送")
        print("task_id =", task_id)

        try:

            print("准备调用 execute_task()")
            print("task_id =", task_id)

            result = execute_task(
                task_id
            )

            print("execute_task() 已返回")
            print("task_id =", task_id)
            print("result =", result)

        except Exception as e:

            print("========================================")
            print("run_task() 执行异常")
            print("task_id =", task_id)
            print("error =", e)
            print("========================================")

            self.task_update.emit(
                task_id,
                "failed",
                0,
                f"任务执行异常: {e}"
            )

            return

        db = SessionLocal()

        try:

            task = db.query(DeploymentTask).filter(
                DeploymentTask.id == task_id
            ).first()

            if not task:

                self.task_update.emit(
                    task_id,
                    "failed",
                    0,
                    "任务不存在"
                )

                return

            if task.status == "success":

                self.task_update.emit(
                    task_id,
                    "success",
                    task.progress or 100,
                    task.message or "部署成功"
                )

            elif task.status == "waiting_user":

                self.task_update.emit(
                    task_id,
                    "waiting_user",
                    task.progress or 70,
                    task.message or "等待人工确认"
                )
            elif task.status == "cancelled":

                self.task_update.emit(
                    task_id,
                    "cancelled",
                    task.progress or 0,
                    task.message or "部署任务已取消"
                )
            elif task.status == "failed":

                self.task_update.emit(
                    task_id,
                    "failed",
                    task.progress or 0,
                    task.message or "部署失败"
                )

            else:

                self.task_update.emit(
                    task_id,
                    task.status or "running",
                    task.progress or 0,
                    task.message or "任务处理中"
                )

        except Exception as e:

            self.task_update.emit(
                task_id,
                "failed",
                0,
                f"读取任务状态失败: {e}"
            )

        finally:

            db.close()

    def stop_task(
            self,
            task_id
    ):
        """
        请求停止指定部署任务。

        停止流程：

        1. 设置 NexusDeploy 停止事件
        2. 查询任务
        3. 查询任务对应设备
        4. 查询任务对应的远程安装程序 PID
        5. 如果存在 PID，则远程结束安装程序
        """

        print("========================================")
        print("DeploymentManager 请求停止任务")
        print("task_id =", task_id)
        print("========================================")

        # ========================================================
        # 第一步
        # 设置 NexusDeploy 停止事件
        # ========================================================

        request_task_stop(task_id)

        # ========================================================
        # 第二步
        # 查询任务
        # ========================================================

        db = SessionLocal()

        try:

            task = db.query(
                DeploymentTask
            ).filter(
                DeploymentTask.id == task_id
            ).first()

            if not task:

                print(
                    "停止任务失败：任务不存在",
                    task_id
                )

                return

            # ====================================================
            # 第三步
            # 查询任务对应设备
            # ====================================================

            device = db.query(
                Device
            ).filter(
                Device.id == task.device_id
            ).first()

            if not device:

                print(
                    "停止任务失败：找不到任务对应设备",
                    "device_id =",
                    task.device_id
                )

                return

        except Exception as e:

            print(
                "停止任务时查询数据库失败：",
                e
            )

            return

        finally:

            db.close()

        # ========================================================
        # 第四步
        # 尝试结束远程安装程序
        # ========================================================

        try:

            terminated = terminate_remote_pid(
                device,
                task_id
            )

            if terminated:

                print("========================================")
                print("远程安装程序已经结束")
                print("task_id =", task_id)
                print("========================================")

                # ====================================================
                # 更新任务状态
                # ====================================================

                db = SessionLocal()

                try:

                    task = db.query(
                        DeploymentTask
                    ).filter(
                        DeploymentTask.id == task_id
                    ).first()

                    if task:

                        task.status = "cancelled"

                        task.progress = 0

                        task.current_step = "任务已取消"

                        task.message = (
                            "用户停止任务，"
                            "远程安装程序已经结束"
                        )

                        db.commit()

                        print(
                            "任务状态已经更新为 cancelled:",
                            task_id
                        )

                except Exception as e:

                    db.rollback()

                    print(
                        "更新任务取消状态失败:",
                        e
                    )

                finally:

                    db.close()

            else:

                print("========================================")
                print("没有成功确认远程安装程序结束")
                print("task_id =", task_id)
                print("========================================")

        except Exception as e:

            print("========================================")
            print("结束远程安装程序时发生异常")
            print("task_id =", task_id)
            print("error =", e)
            print("========================================")

    def clear_task_stop(
            self,
            task_id
    ):
        """
        清除指定任务的停止信号。
        新任务开始前调用。
        """

        clear_task_stop(task_id)

        print("清除任务停止信号")
        print("task_id =", task_id)
    def shutdown(self):

        self.pool.shutdown()