from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QPushButton,
    QComboBox,
    QListWidget,
    QListWidgetItem,
    QLineEdit,
    QFormLayout,
    QMessageBox
)

from PySide6.QtCore import (
    Qt,
    QThread,
    Signal
)


from app.packages.service import get_packages

from app.devices.service import get_devices

from app.deployment.service import (
    create_task,
    get_tasks
)

from app.deployment.manager import DeploymentManager



class DeploymentPage(QWidget):


    def __init__(self):

        super().__init__()
        self.manager = DeploymentManager(
             max_workers=20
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


        create_btn.clicked.connect(

            self.create_deploy_task

        )


        layout.addRow(

            create_btn

        )



        # 任务列表

        self.task_list = QListWidget()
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



        self.manager.submit_tasks(
             task_ids
            )

               
        QMessageBox.information(

            self,

            "成功",

            "部署任务创建成功"

        )


        self.task_list.clear()

        self.load_tasks()





    def load_tasks(self):


        tasks = get_tasks()


        for t in tasks:


            self.task_list.addItem(

                f"任务{t.id}  软件:{t.package_id} 设备:{t.device_id} 状态:{t.status}"

            )
    def refresh_tasks(self):

        self.task_list.clear()

        self.load_tasks()
        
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