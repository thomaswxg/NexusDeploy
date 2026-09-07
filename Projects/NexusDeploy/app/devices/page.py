from PySide6.QtWidgets import (
    QWidget,
    QLineEdit,
    QPushButton,
    QFormLayout,
    QMessageBox,
    QListWidget,
    QHBoxLayout
)


from app.devices.checker import check_device


from app.devices.service import (
    add_device,
    get_devices,
    delete_device,
    update_device,
    update_device_status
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



        add_btn = QPushButton(
            "添加设备"
        )

        add_btn.clicked.connect(
            self.add_device
        )



        update_btn = QPushButton(
            "保存修改"
        )

        update_btn.clicked.connect(
            self.update_device
        )



        delete_btn = QPushButton(
            "删除设备"
        )

        delete_btn.clicked.connect(
            self.delete_device
        )



        check_btn = QPushButton(
            "测试连接"
        )

        check_btn.clicked.connect(
            self.check_device_connection
        )



        button_layout = QHBoxLayout()


        button_layout.addWidget(add_btn)

        button_layout.addWidget(update_btn)

        button_layout.addWidget(delete_btn)

        button_layout.addWidget(check_btn)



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



        result = add_device(data)



        if result is None:


            QMessageBox.warning(

                self,

                "失败",

                "设备添加失败，IP地址可能已经存在"

            )

            return



        QMessageBox.information(

            self,

            "成功",

            "设备添加成功"

        )


        self.load_devices()







    def load_devices(self):


        self.device_list.clear()


        devices = get_devices()



        for d in devices:


            status = d.status or "unknown"



            if status == "online":

                icon = "🟢"

                text = "在线"



            elif status == "offline":

                icon = "🔴"

                text = "离线"



            else:

                icon = "⚪"

                text = "未知"




            self.device_list.addItem(

                f"{icon} {d.hostname}  {d.ip_address}  [{text}]"

            )








    def select_device(
            self,
            item
    ):


        devices = get_devices()



        for d in devices:


            if d.status == "online":

                icon = "🟢"

                status_text = "在线"


            elif d.status == "offline":

                icon = "🔴"

                status_text = "离线"


            else:

                icon = "⚪"

                status_text = "未知"



            text = (

                f"{icon} "
                f"{d.hostname}  "
                f"{d.ip_address}  "
                f"[{status_text}]"

            )



            if text == item.text():


                self.current_device_id = d.id



                self.hostname_input.setText(
                    d.hostname or ""
                )


                self.ip_input.setText(
                    d.ip_address or ""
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


            if d.ip_address in item.text():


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





        result = update_device(

            self.current_device_id,

            data

        )



        if result is False:


            QMessageBox.warning(

                self,

                "失败",

                "修改失败，IP地址可能重复"

            )

            return




        QMessageBox.information(

            self,

            "成功",

            "设备修改成功"

        )


        self.load_devices()











    def check_device_connection(self):


        """
        测试设备连接
        """



        if self.current_device_id is None:


            QMessageBox.warning(

                self,

                "提示",

                "请选择设备"

            )

            return




        ip = self.ip_input.text()


        username = self.username_input.text()


        password = self.password_input.text()





        try:



            result = check_device(

                ip,

                username,

                password

            )




            ping = result.get(
                "ping",
                {}
            )


            smb = result.get(
                "smb",
                {}
            )


            psexec = result.get(
                "psexec",
                {}
            )




            message = f"""

IP地址:
{ip}


Ping:
{"成功" if ping.get("success") else "失败"}


SMB:
{"成功" if smb.get("success") else "失败"}


PsExec:
{"成功" if psexec.get("success") else "失败"}


主机名:
{psexec.get("hostname","")}


状态:
{result.get("message","")}

"""




            if result.get("success"):



                update_device_status(

                    self.current_device_id,

                    "online"

                )



                QMessageBox.information(

                    self,

                    "设备连接成功",

                    message

                )




            else:



                update_device_status(

                    self.current_device_id,

                    "offline"

                )



                QMessageBox.warning(

                    self,

                    "设备连接失败",

                    message

                )




            self.load_devices()




        except Exception as e:



            QMessageBox.critical(

                self,

                "检测异常",

                str(e)

            )