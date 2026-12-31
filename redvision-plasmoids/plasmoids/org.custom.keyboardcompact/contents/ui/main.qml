import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.workspace.components as WorkspaceComponents
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root
    preferredRepresentation: fullRepresentation

    Layout.minimumWidth: label.implicitWidth + 18
    Layout.preferredWidth: Layout.minimumWidth
    Layout.fillHeight: true

    toolTipMainText: switcher.layoutNames.longName || ""
    toolTipSubText: "Нажмите для смены раскладки"

    Rectangle {
        anchors.fill: parent
        anchors.topMargin: 4
        anchors.bottomMargin: 4
        radius: 5
        color: switcher.containsMouse
               ? Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.08)
               : "transparent"

        Behavior on color {
            ColorAnimation { duration: 120 }
        }
    }

    WorkspaceComponents.KeyboardLayoutSwitcher {
        id: switcher
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor

        PlasmaComponents.Label {
            id: label
            anchors.centerIn: parent
            text: {
                const code = (switcher.layoutNames.shortName || "us").toLowerCase()
                if (code === "us" || code === "en") return "ENG"
                if (code === "ru") return "РУС"
                return code.toUpperCase()
            }
            font.pixelSize: 12
            font.bold: false
            color: Kirigami.Theme.textColor
        }
    }
}
