import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as Plasma5Support
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root
    preferredRepresentation: fullRepresentation

    Layout.minimumWidth: 8
    Layout.preferredWidth: 8
    Layout.maximumWidth: 8
    Layout.fillHeight: true

    toolTipMainText: "Показать рабочий стол"
    toolTipSubText: "Наведите для предпросмотра или нажмите (Win + D)"

    property bool isPeeking: false

    // Таймер задержки перед предпросмотром (как в Windows 11 — 400 мс, чтобы не срабатывало случайно)
    Timer {
        id: peekTimer
        interval: 400
        repeat: false
        onTriggered: {
            if (mouseArea.containsMouse && !root.isPeeking) {
                root.isPeeking = true
                executable.exec("qdbus6 org.kde.kglobalaccel /component/kwin org.kde.kglobalaccel.Component.invokeShortcut 'Show Desktop'")
            }
        }
    }

    // Тонкая вертикальная линия-разделитель как в Windows 11
    Rectangle {
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.topMargin: 8
        anchors.bottomMargin: 8
        width: 1
        color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, mouseArea.containsMouse ? 0.55 : 0.18)

        Behavior on color {
            ColorAnimation { duration: 120 }
        }
    }

    // Подсветка + акцентный блик при наведении в угол экрана
    Rectangle {
        anchors.fill: parent
        anchors.leftMargin: 2
        anchors.topMargin: 3
        anchors.bottomMargin: 3
        radius: 3
        color: mouseArea.containsMouse
               ? Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.25)
               : "transparent"
        border.width: mouseArea.containsMouse ? 1 : 0
        border.color: Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.5)

        Behavior on color {
            ColorAnimation { duration: 120 }
        }
    }

    MouseArea {
        id: mouseArea
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor

        onEntered: {
            peekTimer.start()
        }

        onExited: {
            peekTimer.stop()
            if (root.isPeeking) {
                root.isPeeking = false
                executable.exec("qdbus6 org.kde.kglobalaccel /component/kwin org.kde.kglobalaccel.Component.invokeShortcut 'Show Desktop'")
            }
        }

        onClicked: {
            peekTimer.stop()
            if (root.isPeeking) {
                // Если уже включён предпросмотр — клик просто фиксирует рабочий стол
                root.isPeeking = false
            } else {
                // Обычный клик до срабатывания таймера сразу сворачивает/разворачивает окна
                executable.exec("qdbus6 org.kde.kglobalaccel /component/kwin org.kde.kglobalaccel.Component.invokeShortcut 'Show Desktop'")
            }
        }
    }

    Plasma5Support.DataSource {
        id: executable
        engine: "executable"
        connectedSources: []
        onNewData: (sourceName, data) => disconnectSource(sourceName)
        function exec(cmd) {
            connectSource(cmd)
        }
    }
}
