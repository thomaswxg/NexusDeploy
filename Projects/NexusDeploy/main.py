from app.database.db import Base
from app.database.db import engine

from app.database import models
import sys

from PySide6.QtWidgets import QApplication

from app.gui.main_window import NexusDeployWindow
from app.devices import model
Base.metadata.create_all(
    bind=engine
)

def main():

    app = QApplication(
        sys.argv
    )


    window = NexusDeployWindow()

    window.show()


    sys.exit(
        app.exec()
    )



if __name__ == "__main__":

    main()