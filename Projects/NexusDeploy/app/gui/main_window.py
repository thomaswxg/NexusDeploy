from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QPushButton,
    QLabel,
)


from app.config.page import DeployProfilePage
from app.devices.page import DevicePage
from app.packages.page import PackagePage
from app.deployment.page import DeploymentPage

class NexusDeployWindow(QMainWindow):


    def __init__(self):

        super().__init__()


        self.setWindowTitle(
            "NexusDeploy"
        )


        self.resize(
            1200,
            750
        )


        self.create_ui()



    def open_profile_page(self):


        self.profile_window = DeployProfilePage()


        self.profile_window.show()



    def open_device_page(self):


        self.device_window = DevicePage()


        self.device_window.show()



    def create_ui(self):


        main_widget = QWidget()


        self.setCentralWidget(
            main_widget
        )


        main_layout = QHBoxLayout()


        main_widget.setLayout(
            main_layout
        )



        # 左侧菜单

        menu_layout = QVBoxLayout()



        btn_device = QPushButton(
            "设备管理"
        )


        btn_package = QPushButton(
            "软件管理"
        )

        btn_package.clicked.connect(
            self.open_package_page
        )

        btn_deploy = QPushButton(
            "部署任务"
        )
        btn_deploy.clicked.connect(
            self.open_deployment_page
        )

        btn_setting = QPushButton(
            "系统设置"
        )



        # 设备管理按钮

        btn_device.clicked.connect(
            self.open_device_page
        )



        # 系统设置按钮

        btn_setting.clicked.connect(
            self.open_profile_page
        )



        menu_layout.addWidget(
            btn_device
        )


        menu_layout.addWidget(
            btn_package
        )


        menu_layout.addWidget(
            btn_deploy
        )


        menu_layout.addWidget(
            btn_setting
        )


        menu_layout.addStretch()



        # 右侧区域

        content = QLabel(

            "欢迎使用 NexusDeploy\n\n"

            "Windows 批量软件部署平台"

        )


        content.setStyleSheet(
            """
            QLabel {

                font-size:24px;

                padding:50px;

            }
            """
        )



        main_layout.addLayout(

            menu_layout,

            1

        )


        main_layout.addWidget(

            content,

            4

        )
      
    def open_package_page(self):

        self.package_window = PackagePage()

        self.package_window.show()
    def open_deployment_page(self):

        self.deployment_window = DeploymentPage()

        self.deployment_window.show()