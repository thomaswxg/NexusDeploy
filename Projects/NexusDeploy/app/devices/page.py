from PySide6.QtWidgets import (
    QWidget,
    QLineEdit,
    QPushButton,
    QFormLayout,
    QMessageBox,
    QListWidget,
    QListWidgetItem,
    QHBoxLayout,
    QFileDialog,
)
from PySide6.QtCore import Qt


from app.devices.checker import check_device


from app.devices.service import (
    add_device,
    get_devices,
    delete_device,
    update_device,
    update_device_status
)
from app.devices.importer import (
    parse_device_file,
    save_imported_devices,
    write_device_template,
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
        self.password_input.setEchoMode(
            QLineEdit.Password
        )
        self.password_input.setPlaceholderText(
            "每台设备可以使用不同密码"
        )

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

        import_btn = QPushButton(
            "批量导入"
        )
        import_btn.clicked.connect(
            self.import_devices
        )

        template_btn = QPushButton(
            "下载导入模板"
        )
        template_btn.clicked.connect(
            self.download_import_template
        )



        button_layout = QHBoxLayout()


        button_layout.addWidget(add_btn)

        button_layout.addWidget(update_btn)

        button_layout.addWidget(delete_btn)

        button_layout.addWidget(check_btn)


        import_layout = QHBoxLayout()
        import_layout.addWidget(import_btn)
        import_layout.addWidget(template_btn)



        layout.addRow(
            button_layout
        )

        layout.addRow(
            import_layout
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




            item = QListWidgetItem(
                f"{icon} {d.hostname}  {d.ip_address}  [{text}]"
            )
            item.setData(
                Qt.UserRole,
                d.id,
            )
            self.device_list.addItem(item)








    def select_device(
            self,
            item
    ):


        device_id = item.data(Qt.UserRole)



        for d in get_devices():



            if d.id == device_id:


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




        device_id = item.data(Qt.UserRole)

        if device_id is None:
            return

        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定删除设备 {item.text()} 吗？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        delete_device(device_id)
        self.current_device_id = None





        QMessageBox.information(

            self,

            "成功",

            "设备删除成功"

        )


        self.load_devices()









    def import_devices(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择设备清单",
            "",
            "设备清单 (*.csv *.tsv *.txt);;所有文件 (*.*)",
        )
        if not path:
            return

        try:
            parsed = parse_device_file(
                path,
                default_username=self.username_input.text(),
                default_password=self.password_input.text(),
            )
        except Exception as error:
            QMessageBox.critical(self, "导入失败", str(error))
            return

        if not parsed.records:
            details = "\n".join(parsed.errors[:12])
            QMessageBox.warning(
                self,
                "没有可导入设备",
                details or "设备清单中没有有效记录",
            )
            return

        reply = QMessageBox.question(
            self,
            "导入确认",
            (
                f"读取到 {len(parsed.records)} 台有效设备，"
                f"跳过 {len(parsed.errors)} 条异常记录。\n\n"
                "是否覆盖 IP 已存在的设备凭据和名称？"
            ),
            QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
            QMessageBox.No,
        )
        if reply == QMessageBox.Cancel:
            return

        try:
            summary = save_imported_devices(
                parsed.records,
                update_existing=reply == QMessageBox.Yes,
            )
        except Exception as error:
            QMessageBox.critical(self, "导入失败", str(error))
            return

        self.load_devices()

        details = [
            f"新增: {summary.created}",
            f"更新: {summary.updated}",
            f"跳过已有: {summary.skipped}",
            f"文件异常: {len(parsed.errors)}",
        ]
        if parsed.errors:
            details.append("")
            details.extend(parsed.errors[:12])
            if len(parsed.errors) > 12:
                details.append(f"另有 {len(parsed.errors) - 12} 条异常未显示")

        QMessageBox.information(self, "导入完成", "\n".join(details))


    def download_import_template(self):
        path, _ = QFileDialog.getSaveFileName(
            self,
            "保存设备导入模板",
            "NexusDeploy_设备模板.csv",
            "CSV 文件 (*.csv)",
        )
        if not path:
            return

        if not path.lower().endswith(".csv"):
            path += ".csv"

        try:
            write_device_template(path)
        except Exception as error:
            QMessageBox.critical(self, "保存失败", str(error))
            return

        QMessageBox.information(
            self,
            "模板已保存",
            f"请填写设备清单后使用“批量导入”。\n\n{path}",
        )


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
