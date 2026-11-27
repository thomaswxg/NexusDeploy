from app.database.db import Base
from app.database.db import engine
from app.security.credentials import migrate_plaintext_credentials

from app.database import models
import sys

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer


from app.devices import model
Base.metadata.create_all(
    bind=engine
)
migrate_plaintext_credentials(engine)
from app.gui.main_window import NexusDeployWindow

def main():

    app = QApplication(
        sys.argv
    )


    window = NexusDeployWindow()

    window.show()

    if "--smoke-test" in sys.argv:

        QTimer.singleShot(
            250,
            app.quit
        )

    sys.exit(
        app.exec()
    )



if __name__ == "__main__":

    main()
