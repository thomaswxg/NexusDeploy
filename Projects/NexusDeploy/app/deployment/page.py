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
    QTimer
)


from app.packages.service import get_packages

from app.devices.service import get_devices

from app.deployment.service import (
    create_task,
    get_tasks
)


from app.deployment.logger import get_logs

from app.deployment.manager import DeploymentManager



class DeploymentPage(QWidget):


    def __init__(self):

        super().__init__()
        self.manager = DeploymentManager(
             max_workers=20
        )
        self.manager.task_update.connect(
        self.update_task_ui
        )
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



        # 软件选择

        self.package_combo = QComboBox()


        layout.addRow(
            "软件包",
            self.package_combo
        )



        # 设备列表

        self.device_list = QListWidget()


        self.device_list.setSelectionMode(

            QListWidget.MultiSelection

        )


        layout.addRow(

            "目标设备",

            self.device_list

        )



        # 目标路径

        self.path_input = QLineEdit()


        self.path_input.setText(

            r"C:\Temp"

        )


        layout.addRow(

            "目标路径",

            self.path_input

        )



        # 创建按钮

        create_btn = QPushButton(

            "创建部署任务"

        )
        start_btn = QPushButton(
            "开始部署"
        )


        start_btn.clicked.connect(
         self.start_deploy
        )


        layout.addRow(
            start_btn
        )

        create_btn.clicked.connect(

            self.create_deploy_task

        )


        layout.addRow(

            create_btn

        )



        # 任务列表

        self.task_list = QListWidget()
        # 任务日志显示

        self.log_view = QTextEdit()

        self.log_view.setReadOnly(
            True
        )
        # 任务进度条

        self.progress_bar = QProgressBar()

        self.progress_bar.setValue(0)


        layout.addRow(
            "执行进度",
            self.progress_bar
        )
        self.status_label = QLabel(
    "等待执行"
)


        layout.addRow(
            "当前状态",
            self.status_label
        )
        layout.addRow(
            "任务日志",
            self.log_view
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

        layout.addRow(

            "当前任务",

            self.task_list
        
        )



        self.load_packages()

        self.load_devices()

        self.load_tasks()
        self.task_list.itemClicked.connect(
        self.show_task_detail
        )


        self.setLayout(

            layout

        )



    def load_packages(self):


        packages = get_packages()


        for p in packages:


            self.package_combo.addItem(

                p.name,

                p.id

            )





    def load_devices(self):


        devices = get_devices()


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


        self.task_list.clear()

        self.load_tasks()





    def load_tasks(self):


        self.task_list.clear()


        tasks = get_tasks()



        for t in tasks:


            self.task_list.addItem(

                f"任务{t.id} "
                f"软件:{t.package_id} "
                f"设备:{t.device_id} "
                f"状态:{t.status}"

            )
    def refresh_tasks(self):


        current = self.task_list.currentItem()



        self.task_list.clear()


        self.load_tasks()

    def show_task_log(self,item):


        text = item.text()


        try:

            task_id = int(
                text.split()[0]
                .replace("任务","")
            )


        except Exception:


            return



        logs = get_logs(
            task_id
        )



        self.log_view.clear()



        for log in logs:


            self.log_view.append(

                f"{log.level}  {log.message}"

            )     
    def deploy_finished(
        self,
        task_id,
        result
    ):
    

        print(
        "任务完成:",
        task_id,
        result
    )


        self.refresh_tasks()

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
    def show_task_detail(self,item):


        text = item.text()


        try:

            task_id = int(
                text.split()[0]
                .replace(
                    "任务",
                    ""
                )
            )

        except:


            return



        from app.deployment.service import get_task



        task = get_task(
            task_id
        )



        if task is None:

            return



        #
        # 状态
        #

        status = task.status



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
                "正在远程安装",
                70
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
            )

        }



        text, value = status_map.get(

            status,

            (
                status,
                0
            )

        )



        self.status_label.setText(
            text
        )


        self.progress_bar.setValue(
            value
        )



        #
        # 日志
        #

        logs = get_logs(
            task_id
        )



        self.log_view.clear()



        for log in logs:


            self.log_view.append(

                f"{log.level}  {log.message}"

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