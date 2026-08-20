from PySide6.QtWidgets import (
    QWidget,
    QLineEdit,
    QPushButton,
    QFormLayout,
    QMessageBox,
    QListWidget
)


from app.config.service import (
    save_profile,
    get_profiles
)



class DeployProfilePage(QWidget):


    def __init__(self):

        super().__init__()


        self.setWindowTitle(
            "部署配置"
        )


        self.resize(
            600,
            600
        )


        self.create_ui()



    def create_ui(self):


        layout = QFormLayout()



        # 已有配置列表

        self.profile_list = QListWidget()



        # 输入框

        self.name_input = QLineEdit()

        self.network_input = QLineEdit()

        self.username_input = QLineEdit()

        self.password_input = QLineEdit()

        self.drive_input = QLineEdit()

        self.path_input = QLineEdit()

        self.command_input = QLineEdit()



        # 密码显示隐藏

        self.password_input.setEchoMode(
            QLineEdit.Password
        )



        # 添加表单

        layout.addRow(
            "配置名称",
            self.name_input
        )


        layout.addRow(
            "目标网段",
            self.network_input
        )


        layout.addRow(
            "用户名",
            self.username_input
        )


        layout.addRow(
            "密码",
            self.password_input
        )


        layout.addRow(
            "目标盘符",
            self.drive_input
        )


        layout.addRow(
            "安装目录",
            self.path_input
        )


        layout.addRow(
            "执行参数",
            self.command_input
        )



        # 保存按钮

        save_btn = QPushButton(
            "保存配置"
        )


        save_btn.clicked.connect(
            self.save_config
        )


        layout.addRow(
            save_btn
        )



        # 已保存配置

        layout.addRow(
            "已有配置",
            self.profile_list
        )



        # 加载配置列表

        self.load_profiles()



        # 点击列表事件

        self.profile_list.itemClicked.connect(
            self.select_profile
        )



        self.setLayout(
            layout
        )



    def save_config(self):


        data = {


            "name":
            self.name_input.text(),


            "network":
            self.network_input.text(),


            "username":
            self.username_input.text(),


            "password":
            self.password_input.text(),


            "drive":
            self.drive_input.text(),


            "target_path":
            self.path_input.text(),


            "command":
            self.command_input.text()

        }



        save_profile(
            data
        )



        QMessageBox.information(

            self,

            "成功",

            "部署配置保存成功"

        )



        # 保存后刷新列表

        self.profile_list.clear()


        self.load_profiles()



    def load_profiles(self):


        profiles = get_profiles()



        for p in profiles:


            self.profile_list.addItem(

                p.name

            )



    def select_profile(
        self,
        item
    ):


        profiles = get_profiles()



        for p in profiles:


            if p.name == item.text():


                self.name_input.setText(
                    p.name
                )


                self.network_input.setText(
                    p.network
                )


                self.username_input.setText(
                    p.username
                )


                self.password_input.setText(
                    p.password
                )


                self.drive_input.setText(
                    p.drive
                )


                self.path_input.setText(
                    p.target_path
                )


                self.command_input.setText(
                    p.command
                )


                break