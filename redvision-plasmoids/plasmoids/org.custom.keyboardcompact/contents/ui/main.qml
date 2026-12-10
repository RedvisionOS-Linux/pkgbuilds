import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.workspace.components as WorkspaceComponents
import org.kde.plasma.plasma5support as Plasma5Support
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root
    preferredRepresentation: fullRepresentation

    Layout.minimumWidth: label.implicitWidth + 14
    Layout.preferredWidth: Layout.minimumWidth
    Layout.fillHeight: true

    toolTipMainText: switcher.layoutNames.longName || ""
    toolTipSubText: "Нажмите для смены раскладки"

    Plasma5Support.DataSource {
        id: layoutRunner
        engine: "executable"
        connectedSources: []
        onNewData: (sourceName, data) => disconnectSource(sourceName)
        function nextLayout() {
            connectSource("dbus-send --session --type=method_call --dest=org.kde.keyboard /Layouts org.kde.KeyboardLayouts.switchToNextLayout")
        }
    }

    Rectangle {
        anchors.fill: parent
        anchors.topMargin: 4
        anchors.bottomMargin: 4
        radius: 5
        color: clickArea.containsMouse ? Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.08) : "transparent"

        Behavior on color {
            ColorAnimation { duration: 120 }
        }
    }

    WorkspaceComponents.KeyboardLayoutSwitcher {
        id: switcher
        anchors.fill: parent

        PlasmaComponents.Label {
            id: label
            anchors.centerIn: parent
            text: {
                const code = (switcher.layoutNames.shortName || "us").toLowerCase();
                if (code === "us" || code === "en") return "ENG";
                if (code === "ru") return "РУС";
                return code.toUpperCase();
            }
            font.pixelSize: 12
            font.bold: false
            color: Kirigami.Theme.textColor
        }
    }

    MouseArea {
        id: clickArea
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: layoutRunner.nextLayout()
    }
}
