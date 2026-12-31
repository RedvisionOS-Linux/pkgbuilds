import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.extras as PlasmaExtras
import org.kde.plasma.workspace.calendar as PlasmaCalendar
import org.kde.plasma.plasma5support as Plasma5Support
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root

    preferredRepresentation: compactRepresentation

    readonly property bool showSeconds: Plasmoid.configuration.showSeconds
    readonly property string dateFormat: Plasmoid.configuration.dateFormat || "dd.MM.yyyy"
    readonly property int timeFontSize: Plasmoid.configuration.timeFontSize || 12
    readonly property int dateFontSize: Plasmoid.configuration.dateFontSize || 11

    Plasma5Support.DataSource {
        id: timeSource
        engine: "time"
        connectedSources: ["Local"]
        interval: 1000
    }

    readonly property var currentDateTime: timeSource.data["Local"] ? timeSource.data["Local"]["DateTime"] : new Date()

    toolTipMainText: Qt.formatDate(currentDateTime, "dddd, d MMMM yyyy")
    toolTipSubText: Qt.formatTime(currentDateTime, "HH:mm:ss")

    compactRepresentation: MouseArea {
        id: mouseArea
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.expanded = !root.expanded

        Layout.minimumWidth: contentColumn.implicitWidth + 16
        Layout.preferredWidth: Layout.minimumWidth
        Layout.fillHeight: true

        Rectangle {
            anchors.fill: parent
            anchors.topMargin: 4
            anchors.bottomMargin: 4
            radius: 5
            color: mouseArea.containsMouse || root.expanded
                   ? Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.08)
                   : "transparent"
            border.width: mouseArea.containsMouse || root.expanded ? 1 : 0
            border.color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.14)

            Behavior on color {
                ColorAnimation { duration: 120 }
            }
        }

        Column {
            id: contentColumn
            anchors.right: parent.right
            anchors.rightMargin: 8
            anchors.verticalCenter: parent.verticalCenter
            spacing: 1

            PlasmaComponents.Label {
                id: timeLabel
                anchors.right: parent.right
                text: Qt.formatTime(root.currentDateTime, root.showSeconds ? "HH:mm:ss" : "HH:mm")
                font.pixelSize: root.timeFontSize
                font.bold: false
                color: Kirigami.Theme.textColor
                horizontalAlignment: Text.AlignRight
            }

            PlasmaComponents.Label {
                id: dateLabel
                anchors.right: parent.right
                text: Qt.formatDate(root.currentDateTime, root.dateFormat)
                font.pixelSize: root.dateFontSize
                font.bold: false
                opacity: 0.9
                color: Kirigami.Theme.textColor
                horizontalAlignment: Text.AlignRight
            }
        }
    }

    fullRepresentation: PlasmaExtras.Representation {
        Layout.minimumWidth: 320
        Layout.minimumHeight: 320
        Layout.preferredWidth: 340
        Layout.preferredHeight: 340

        PlasmaCalendar.EventPluginsManager {
            id: eventPluginsManager
            enabledPlugins: []
        }

        PlasmaCalendar.MonthView {
            id: monthView
            anchors.fill: parent
            anchors.margins: Kirigami.Units.smallSpacing
            borderOpacity: 0.25
            eventPluginsManager: eventPluginsManager
            firstDayOfWeek: Qt.locale().firstDayOfWeek
            today: root.currentDateTime
        }
    }
}
