from PySide6.QtWidgets import (
    QWidget,
    QLineEdit,
    QPushButton,
    QFormLayout,
    QMessageBox,
    QListWidget,
    QHBoxLayout
)


from app.devices.service import (
    add_device,
    get_devices,
    delete_device,
    update_device
)



class DevicePage(QWidget):


    def __init__(self):

        super().__init__()


        self.current_device_id = None


        self.setWindowTitle(
            "终端设备管理"
        )


        self.resize(
            600,
            600
        )


        self.create_ui()



    def create_ui(self):


        layout = QFormLayout()


        self.device_list = QListWidget()



        self.hostname_input = QLineEdit()

        self.ip_input = QLineEdit()

        self.username_input = QLineEdit()

        self.password_input = QLineEdit()

        self.drive_input = QLineEdit()

        self.remark_input = QLineEdit()



        layout.addRow(
            "设备名称",
            self.hostname_input
        )


        layout.addRow(
            "IP地址",
            self.ip_input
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
            "备注",
            self.remark_input
        )



        # 添加设备按钮

        add_btn = QPushButton(
            "添加设备"
        )


        add_btn.clicked.connect(
            self.add_device
        )



        # 保存修改按钮

        update_btn = QPushButton(
            "保存修改"
        )


        update_btn.clicked.connect(
            self.update_device
        )



        # 删除设备按钮

        delete_btn = QPushButton(
            "删除设备"
        )


        delete_btn.clicked.connect(
            self.delete_device
        )



        button_layout = QHBoxLayout()


        button_layout.addWidget(
            add_btn
        )


        button_layout.addWidget(
            update_btn
        )


        button_layout.addWidget(
            delete_btn
        )



        layout.addRow(
            button_layout
        )



        layout.addRow(
            "设备列表",
            self.device_list
        )



        self.load_devices()



        self.device_list.itemClicked.connect(
            self.select_device
        )



        self.setLayout(
            layout
        )



    # 添加设备

    def add_device(self):


        data = {


            "hostname":
            self.hostname_input.text(),


            "ip_address":
            self.ip_input.text(),


            "username":
            self.username_input.text(),


            "password":
            self.password_input.text(),


            "drive":
            self.drive_input.text(),


            "remark":
            self.remark_input.text()

        }



        add_device(
            data
        )



        QMessageBox.information(

            self,

            "成功",

            "设备添加成功"

        )



        self.load_devices()



    # 加载设备列表

    def load_devices(self):


        self.device_list.clear()


        devices = get_devices()



        for d in devices:


            self.device_list.addItem(

                f"{d.hostname}  {d.ip_address}"

            )



    # 点击设备回填

    def select_device(self, item):


        devices = get_devices()



        for d in devices:


            text = f"{d.hostname}  {d.ip_address}"



            if text == item.text():


                self.current_device_id = d.id



                self.hostname_input.setText(
                    d.hostname
                )


                self.ip_input.setText(
                    d.ip_address
                )


                self.username_input.setText(
                    d.username or ""
                )


                self.password_input.setText(
                    d.password or ""
                )


                self.drive_input.setText(
                    d.drive or ""
                )


                self.remark_input.setText(
                    d.remark or ""
                )


                break



    # 删除设备

    def delete_device(self):


        item = self.device_list.currentItem()



        if item is None:


            QMessageBox.warning(

                self,

                "提示",

                "请选择设备"

            )


            return



        devices = get_devices()



        for d in devices:


            text = f"{d.hostname}  {d.ip_address}"



            if text == item.text():


                delete_device(

                    d.id

                )


                break



        QMessageBox.information(

            self,

            "成功",

            "设备删除成功"

        )


        self.load_devices()



    # 保存修改

    def update_device(self):


        if self.current_device_id is None:


            QMessageBox.warning(

                self,

                "提示",

                "请选择设备"

            )


            return



        data = {


            "hostname":
            self.hostname_input.text(),


            "ip_address":
            self.ip_input.text(),


            "username":
            self.username_input.text(),


            "password":
            self.password_input.text(),


            "drive":
            self.drive_input.text(),


            "remark":
            self.remark_input.text()

        }



        update_device(

            self.current_device_id,

            data

        )



        QMessageBox.information(

            self,

            "成功",

            "设备修改成功"

        )



        self.load_devices()