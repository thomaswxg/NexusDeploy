from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QPushButton,
    QComboBox,
    QListWidget,
    QListWidgetItem,
    QLineEdit,
    QFormLayout,
    QMessageBox,
    QTextEdit,
    QProgressBar
)

from PySide6.QtCore import (
    Qt,
    QTimer,
    QObject,
    Signal,
    QThread
)


from app.packages.service import get_packages

from app.devices.service import get_devices

from app.deployment.service import (
    create_task,
    get_tasks,
    get_task
)

from app.deployment.logger import get_logs

from app.deployment.manager import DeploymentManager

from app.deployment.resume import resume_task



class ResumeWorker(QThread):

    finished = Signal(bool)


    def __init__(
            self,
            task_id,
            result
    ):

        super().__init__()

        self.task_id = task_id

        self.result = result



    def run(self):

        try:

            result = resume_task(
                self.task_id,
                self.result
            )


            self.finished.emit(
                result
            )


        except Exception as e:


            print(
                "resume_task异常:",
                e
            )


            self.finished.emit(
                False
            )





class DeploymentPage(QWidget):


    def __init__(self):

        super().__init__()


        self.manager = DeploymentManager(
            max_workers=20
        )


        self.manager.task_update.connect(
            self.update_task_ui
        )


        self.resume_worker = None


        self.current_waiting_task_id = None
        # 当前选中的任务
        self.current_selected_task_id = None
        
        # 当前正在运行的任务
        self.running_task_ids = set()


        self.timer = QTimer()


        self.timer.timeout.connect(
            self.refresh_tasks
        )


        self.timer.start(
            3000
        )



        self.setWindowTitle(
            "部署任务管理"
        )


        self.resize(
            700,
            600
        )


        self.create_ui()





    def create_ui(self):


        layout = QFormLayout()



        #
        # 软件选择
        #

        self.package_combo = QComboBox()


        layout.addRow(
            "软件包",
            self.package_combo
        )



        #
        # 设备列表
        #

        self.device_list = QListWidget()


        self.device_list.setSelectionMode(
            QListWidget.MultiSelection
        )


        layout.addRow(
            "目标设备",
            self.device_list
        )



        #
        # 目标路径
        #

        self.path_input = QLineEdit()


        self.path_input.setText(
            r"C:\Temp"
        )


        layout.addRow(
            "目标路径",
            self.path_input
        )



        #
        # 创建任务
        #

        create_btn = QPushButton(
            "创建部署任务"
        )


        create_btn.clicked.connect(
            self.create_deploy_task
        )


        layout.addRow(
            create_btn
        )



        #
        # 开始部署
        #

        start_btn = QPushButton(
            "开始部署"
        )


        start_btn.clicked.connect(
            self.start_deploy
        )


        layout.addRow(
            start_btn
        )

                #
        # 停止当前选中的部署任务
        #

        self.stop_btn = QPushButton(
            "停止当前任务"
        )

        self.stop_btn.clicked.connect(
            self.stop_deploy
        )

        self.stop_btn.setEnabled(
            False
        )

        layout.addRow(
            self.stop_btn
        )

        #
        # 人工确认区域
        #

        self.manual_confirm_label = QLabel(
            "当前没有等待人工确认任务"
        )


        layout.addRow(
            "人工确认状态",
            self.manual_confirm_label
        )



        self.manual_success_btn = QPushButton(
            "安装成功，继续"
        )


        self.manual_failed_btn = QPushButton(
            "安装失败"
        )


        self.manual_cancel_btn = QPushButton(
            "取消安装"
        )



        self.manual_success_btn.setEnabled(
            False
        )

        self.manual_failed_btn.setEnabled(
            False
        )

        self.manual_cancel_btn.setEnabled(
            False
        )



        self.manual_success_btn.clicked.connect(
            lambda:
            self.manual_resume("success")
        )


        self.manual_failed_btn.clicked.connect(
            lambda:
            self.manual_resume("failed")
        )


        self.manual_cancel_btn.clicked.connect(
            lambda:
            self.manual_resume("cancel")
        )



        layout.addRow(
            self.manual_success_btn
        )


        layout.addRow(
            self.manual_failed_btn
        )


        layout.addRow(
            self.manual_cancel_btn
        )



        #
        # 进度
        #

        self.progress_bar = QProgressBar()


        self.progress_bar.setValue(
            0
        )


        layout.addRow(
            "执行进度",
            self.progress_bar
        )



        #
        # 状态
        #

        self.status_label = QLabel(
            "等待执行"
        )


        layout.addRow(
            "当前状态",
            self.status_label
        )



        #
        # 日志
        #

        self.log_view = QTextEdit()


        self.log_view.setReadOnly(
            True
        )


        layout.addRow(
            "任务日志",
            self.log_view
        )



        #
        # 任务列表
        #

        self.task_list = QListWidget()


        self.task_list.itemClicked.connect(
            self.show_task_detail
        )


        layout.addRow(
            "当前任务",
            self.task_list
        )



        refresh_btn = QPushButton(
            "刷新任务状态"
        )


        refresh_btn.clicked.connect(
            self.refresh_tasks
        )


        layout.addRow(
            refresh_btn
        )



        self.load_packages()

        self.load_devices()

        self.load_tasks()


        self.refresh_tasks()



        self.setLayout(
            layout
        )
    def load_packages(self):


        packages = get_packages()


        self.package_combo.clear()


        for p in packages:


            self.package_combo.addItem(

                p.name,

                p.id

            )





    def load_devices(self):


        devices = get_devices()


        self.device_list.clear()


        for d in devices:


            item = QListWidgetItem(

                f"{d.hostname}  {d.ip_address}"

            )


            item.setData(

                Qt.UserRole,

                d.id

            )


            self.device_list.addItem(

                item

            )





    def create_deploy_task(self):


        package_id = (

            self.package_combo.currentData()

        )


        selected_items = (

            self.device_list.selectedItems()

        )


        if not selected_items:


            QMessageBox.warning(

                self,

                "提示",

                "请选择设备"

            )

            return



        target_path = (

            self.path_input.text()

        )



        task_ids = []



        for item in selected_items:


            device_id = item.data(
                Qt.UserRole
            )


            task = create_task({

                "package_id": package_id,

                "device_id": device_id,

                "target_path": target_path,

                "status": "pending"

            })



            print(

                "创建部署任务:",

                task.id

            )


            task_ids.append(

                task.id

            )



        self.pending_task_ids = task_ids



        QMessageBox.information(

            self,

            "成功",

            "部署任务创建成功"

        )


        self.refresh_tasks()





    def load_tasks(self):


        self.task_list.clear()


        tasks = get_tasks()
        self.current_waiting_task_id = None


        for t in tasks:


            self.task_list.addItem(

                f"任务{t.id} "
                f"软件:{t.package_id} "
                f"设备:{t.device_id} "
                f"状态:{t.status}"

            )





    def refresh_tasks(self):

        selected_task_id = (
            self.current_selected_task_id
        )

        self.task_list.clear()

        self.load_tasks()


        from app.deployment.service import get_tasks

        tasks = get_tasks()


        self.current_waiting_task_id = None


        for t in tasks:

            if t.status == "waiting_user":

                self.current_waiting_task_id = t.id

                break



        if self.current_waiting_task_id:


            self.manual_confirm_label.setText(
                f"等待人工确认任务: {self.current_waiting_task_id}"
            )


            self.manual_success_btn.setEnabled(True)

            self.manual_failed_btn.setEnabled(True)

            self.manual_cancel_btn.setEnabled(True)



        else:


            self.manual_confirm_label.setText(
                "当前没有需要人工确认的任务"
            )


            self.manual_success_btn.setEnabled(False)

            self.manual_failed_btn.setEnabled(False)

            self.manual_cancel_btn.setEnabled(False)
        #
        # 根据当前选中任务状态更新停止按钮
        #

        if selected_task_id:

            selected_task = get_task(
                selected_task_id
            )

            if selected_task:

                self.current_selected_task_id = (
                    selected_task_id
                )

                if selected_task.status in (
                    "uploading",
                    "installing",
                    "verifying",
                    "waiting_user"
                ):

                    self.stop_btn.setEnabled(
                        True
                    )

                else:

                    self.stop_btn.setEnabled(
                        False
                    )




    def manual_resume(
            self,
            result
    ):



        task_id = self.current_waiting_task_id



        if not task_id:


            QMessageBox.warning(

                self,

                "提示",

                "当前没有等待人工确认任务"

            )

            return



        if result == "success":


            reply = QMessageBox.question(

                self,

                "确认安装完成",

                f"是否确认任务 {task_id} 已安装完成？",

                QMessageBox.Yes |

                QMessageBox.No

            )


            if reply != QMessageBox.Yes:

                return



        elif result == "failed":


            reply = QMessageBox.question(

                self,

                "确认失败",

                f"是否确认任务 {task_id} 安装失败？",

                QMessageBox.Yes |

                QMessageBox.No

            )


            if reply != QMessageBox.Yes:

                return



        elif result == "cancel":


            reply = QMessageBox.question(

                self,

                "取消安装",

                f"是否取消任务 {task_id}？",

                QMessageBox.Yes |

                QMessageBox.No

            )


            if reply != QMessageBox.Yes:

                return



        #
        # 禁止重复点击
        #

        self.manual_success_btn.setEnabled(
            False
        )


        self.manual_failed_btn.setEnabled(
            False
        )


        self.manual_cancel_btn.setEnabled(
            False
        )



        self.manual_confirm_label.setText(

            f"任务 {task_id} 正在恢复执行..."

        )



        #
        # 后台线程执行resume
        #

        self.resume_worker = ResumeWorker(

            task_id,

            result

        )


        self.resume_worker.finished.connect(

            self.resume_finished

        )


        self.resume_worker.start()





    def resume_finished(
            self,
            success
):


        self.resume_worker = None
        self.current_waiting_task_id = None
        self.manual_confirm_label.setText(
            "当前没有需要人工确认的任务"
        )


        self.manual_success_btn.setEnabled(False)

        self.manual_failed_btn.setEnabled(False)

        self.manual_cancel_btn.setEnabled(False)



        # ==============================
        # 刷新任务列表
        # ==============================

        self.refresh_tasks()



        if success:


            QMessageBox.information(

                self,

                "完成",

                "安装验证成功"

            )


        else:


            QMessageBox.warning(

                self,

                "失败",

                "安装验证失败"

            )

    def start_deploy(self):


        tasks = get_tasks()


        task_ids = []


        for t in tasks:


            if t.status == "pending":


                task_ids.append(

                    t.id

                )



        if not task_ids:


            QMessageBox.warning(

                self,

                "提示",

                "没有待执行任务"

            )

            return



        self.manager.submit_tasks(

            task_ids

        )



        QMessageBox.information(

            self,

            "开始部署",

            f"已启动 {len(task_ids)} 个任务"

        )





    def show_task_detail(
            self,
            item
    ):


        text = item.text()


        try:


            task_id = int(

                text.split()[0]

                .replace(

                    "任务",

                    ""

                )

            )


        except Exception:


            return



        task = get_task(

            task_id

        )



        if task is None:


            return

                # 保存当前选中的任务
        self.current_selected_task_id = task_id

        # 只有正在运行的任务允许停止
        if task.status in (
            "uploading",
            "installing",
            "verifying",
            "waiting_user"
        ):
            self.stop_btn.setEnabled(True)
        else:
            self.stop_btn.setEnabled(False)

        status_map = {


            "pending":

            (

                "等待执行",

                0

            ),



            "uploading":

            (

                "正在上传软件",

                30

            ),



            "installing":

            (

                "正在安装",

                70

            ),



            "waiting_user":

            (

                "等待人工确认",

                80

            ),



            "verifying":

            (

                "正在验证安装结果",

                90

            ),



            "success":

            (

                "部署成功",

                100

            ),



            "failed":

            (

                "部署失败",

                0

            ),

            "cancelled":
            (
                "部署已取消",
                0
            )

        }



        text, value = status_map.get(

            task.status,

            (

                task.status,

                0

            )

        )



        self.status_label.setText(

            text

        )


        self.progress_bar.setValue(

            value

        )



        logs = get_logs(

            task_id

        )



        self.log_view.clear()



        for log in logs:


            self.log_view.append(

                f"{log.level}  {log.message}"

            )



    def stop_deploy(self):

        task_id = self.current_selected_task_id

        if not task_id:

            QMessageBox.warning(
                self,
                "提示",
                "请先在任务列表中选择一个任务"
            )

            return

        task = get_task(
            task_id
        )

        if task is None:

            QMessageBox.warning(
                self,
                "提示",
                "任务不存在"
            )

            return

        if task.status not in (
            "uploading",
            "installing",
            "verifying",
            "waiting_user"
        ):

            QMessageBox.information(
                self,
                "提示",
                f"任务 {task_id} 当前状态为：{task.status}\n"
                "当前不能停止。"
            )

            return

        reply = QMessageBox.question(
            self,
            "确认停止",
            f"是否停止任务 {task_id}？",
            QMessageBox.Yes |
            QMessageBox.No
        )

        if reply != QMessageBox.Yes:
            return

        print("========================================")
        print("GUI 请求停止部署任务")
        print("task_id =", task_id)
        print("========================================")

        try:

            self.manager.stop_task(
                task_id
            )

        except Exception as e:

            QMessageBox.critical(
                self,
                "停止失败",
                f"发送停止请求失败：{e}"
            )

            return

        self.stop_btn.setEnabled(
            False
        )

        self.status_label.setText(
            "正在停止任务..."
        )

        self.manual_confirm_label.setText(
            f"任务 {task_id} 正在停止..."
        )

        self.log_view.append(
            f"WARNING 请求停止任务 {task_id}"
        )

    def get_current_task_id(self):


        return self.current_waiting_task_id





    #
    # 保留兼容旧调用
    #

    def resume_current_task(self):


        if not self.current_waiting_task_id:


            QMessageBox.warning(

                self,

                "提示",

                "当前没有等待确认任务"

            )


            return



        self.manual_resume(

            "success"

        )





    def confirm_install(self):


        self.manual_resume(

            "success"

        )





    def failed_install(self):


        self.manual_resume(

            "failed"

        )





    def cancel_install(self):


        self.manual_resume(

            "cancel"

        )





    def update_task_ui(
            self,
            task_id,
            status,
            progress,
            message
    ):


        self.progress_bar.setValue(

            progress

        )


        self.status_label.setText(

            message

        )


        self.log_view.append(

            f"{status.upper()} {message}"

        )


        self.refresh_tasks()