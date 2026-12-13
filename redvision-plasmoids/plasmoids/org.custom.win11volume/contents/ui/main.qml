import QtQuick
import QtQuick.Layouts
import QtQuick.Window
import QtQuick.Controls as QQC2
import org.kde.plasma.plasmoid
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.extras as PlasmaExtras
import org.kde.plasma.plasma5support as Plasma5Support
import org.kde.plasma.private.volume as Volume
import org.kde.plasma.private.mpris as Mpris
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root

    preferredRepresentation: compactRepresentation

    readonly property bool cfgShowPlayer: Plasmoid.configuration.showPlayer !== undefined ? Plasmoid.configuration.showPlayer : true
    readonly property bool cfgShowVisualizer: Plasmoid.configuration.showVisualizer !== undefined ? Plasmoid.configuration.showVisualizer : true
    readonly property bool cfgShowMic: Plasmoid.configuration.showMic !== undefined ? Plasmoid.configuration.showMic : true
    readonly property bool cfgShowHud: Plasmoid.configuration.showHud !== undefined ? Plasmoid.configuration.showHud : true
    readonly property int cfgWheelStep: Plasmoid.configuration.wheelStep || 5

    Volume.SinkModel {
        id: sinkModel
    }

    Volume.SinkInputModel {
        id: sinkInputModel
    }

    Volume.SourceModel {
        id: sourceModel
    }

    Mpris.Mpris2Model {
        id: mprisModel
    }

    property var activeSink: null
    property int activeSinkIndex: 0
    property var activeSource: null
    property int activeSourceIndex: 0

    function refreshDevices() {
        let foundSink = null
        let sIdx = 0
        for (let i = 0; i < sinkModel.rowCount(); i++) {
            const idxObj = sinkModel.index(i, 0)
            const pObj = sinkModel.data(idxObj, sinkModel.role("PulseObject"))
            if (pObj) {
                if (!foundSink) { foundSink = pObj; sIdx = i }
                if (pObj.default) { foundSink = pObj; sIdx = i; break }
            }
        }
        activeSink = foundSink
        activeSinkIndex = sIdx

        let foundSrc = null
        let srcIdx = 0
        for (let j = 0; j < sourceModel.rowCount(); j++) {
            const idxObj2 = sourceModel.index(j, 0)
            const pObj2 = sourceModel.data(idxObj2, sourceModel.role("PulseObject"))
            if (pObj2 && !pObj2.name.endsWith(".monitor")) {
                if (!foundSrc) { foundSrc = pObj2; srcIdx = j }
                if (pObj2.default) { foundSrc = pObj2; srcIdx = j; break }
            }
        }
        activeSource = foundSrc
        activeSourceIndex = srcIdx
    }

    Connections {
        target: sinkModel
        function onRowsInserted() { root.refreshDevices() }
        function onRowsRemoved() { root.refreshDevices() }
        function onDataChanged() { root.refreshDevices() }
        function onModelReset() { root.refreshDevices() }
    }

    Connections {
        target: sourceModel
        function onRowsInserted() { root.refreshDevices() }
        function onRowsRemoved() { root.refreshDevices() }
        function onDataChanged() { root.refreshDevices() }
        function onModelReset() { root.refreshDevices() }
    }

    Component.onCompleted: refreshDevices()

    readonly property real normVol: Volume.PulseAudio.NormalVolume > 0 ? Volume.PulseAudio.NormalVolume : 65536
    readonly property int volumePercent: activeSink ? Math.round((activeSink.volume / normVol) * 100) : 0
    readonly property bool isMuted: activeSink ? activeSink.muted : false

    readonly property int micPercent: activeSource ? Math.round((activeSource.volume / normVol) * 100) : 0
    readonly property bool isMicMuted: activeSource ? activeSource.muted : false

    function setSinkVolumePercent(pct) {
        if (!activeSink) return
        const clamped = Math.max(0, Math.min(100, pct))
        activeSink.volume = Math.round((clamped / 100) * normVol)
        if (clamped > 0 && activeSink.muted) activeSink.muted = false
    }

    function setSourceVolumePercent(pct) {
        if (!activeSource) return
        const clamped = Math.max(0, Math.min(100, pct))
        activeSource.volume = Math.round((clamped / 100) * normVol)
        if (clamped > 0 && activeSource.muted) activeSource.muted = false
    }

    function triggerHud() {
        if (!cfgShowHud || root.expanded) return
        const gPos = panelIconArea.mapToGlobal(panelIconArea.width / 2, 0)
        hudWindow.x = Math.max(12, Math.min(Screen.width - hudWindow.width - 12, Math.round(gPos.x - hudWindow.width / 2)))
        hudWindow.y = Math.max(12, Math.round(gPos.y - hudWindow.height - 12))
        hudWindow.visible = true
        hudWindow.hudOpacity = 1.0
        hudHideTimer.restart()
    }

    function stepVolume(deltaPct) {
        setSinkVolumePercent(volumePercent + deltaPct)
        triggerHud()
    }

    readonly property string volumeIconName: {
        if (isMuted || volumePercent === 0) return "audio-volume-muted"
        if (volumePercent < 34) return "audio-volume-low"
        if (volumePercent < 67) return "audio-volume-medium"
        return "audio-volume-high"
    }

    // Нативное полупрозрачное HUD-окно при прокрутке колесом мыши (без PlasmaCore.Dialog)
    Window {
        id: hudWindow
        width: 210
        height: 44
        visible: false
        color: "transparent"
        flags: Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus

        property real hudOpacity: 0.0

        Timer {
            id: hudHideTimer
            interval: 1350
            repeat: false
            onTriggered: {
                hudWindow.hudOpacity = 0.0
                hudCloseDelay.restart()
            }
        }

        Timer {
            id: hudCloseDelay
            interval: 180
            repeat: false
            onTriggered: {
                if (hudWindow.hudOpacity === 0.0) hudWindow.visible = false
            }
        }

        Rectangle {
            anchors.fill: parent
            radius: 10
            opacity: hudWindow.hudOpacity
            color: Qt.rgba(Kirigami.Theme.backgroundColor.r, Kirigami.Theme.backgroundColor.g, Kirigami.Theme.backgroundColor.b, 0.92)
            border.width: 1
            border.color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.16)

            Behavior on opacity {
                NumberAnimation { duration: 160; easing.type: Easing.OutCubic }
            }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 12
                anchors.rightMargin: 12
                spacing: 10

                Kirigami.Icon {
                    width: 18
                    height: 18
                    source: root.volumeIconName
                }

                Rectangle {
                    Layout.fillWidth: true
                    height: 5
                    radius: 2.5
                    color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.16)

                    Rectangle {
                        width: parent.width * (root.isMuted ? 0 : (root.volumePercent / 100.0))
                        height: parent.height
                        radius: 2.5
                        color: Kirigami.Theme.highlightColor

                        Behavior on width {
                            NumberAnimation { duration: 80; easing.type: Easing.OutCubic }
                        }
                    }
                }

                PlasmaComponents.Label {
                    Layout.minimumWidth: 32
                    horizontalAlignment: Text.AlignRight
                    text: root.isMuted ? "Mute" : (root.volumePercent + "%")
                    font.pixelSize: 11
                    font.bold: true
                }
            }
        }
    }

    // Потоковый визуализатор cava (работает только пока открыто всплывающее окно)
    property var cavaBars: [4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4]

    Plasma5Support.DataSource {
        id: cavaProc
        engine: "executable"
        connectedSources: []
        onNewData: (sourceName, data) => {
            disconnectSource(sourceName)
            if (sourceName.indexOf("cat ") === 0 && data.stdout) {
                const raw = data.stdout.trim()
                if (raw.length > 0) {
                    const parts = raw.split(";").filter(s => s.length > 0)
                    if (parts.length > 0) {
                        let arr = []
                        for (let i = 0; i < 24; i++) {
                            const val = i < parts.length ? parseInt(parts[i], 10) : 0
                            arr.push(isNaN(val) ? 4 : Math.max(4, Math.min(100, val)))
                        }
                        root.cavaBars = arr
                    }
                }
            }
        }
        function exec(cmd) {
            connectSource(cmd)
        }
    }

    onExpandedChanged: {
        if (root.expanded) {
            hudWindow.visible = false
            if (root.cfgShowPlayer && root.cfgShowVisualizer) {
                cavaProc.exec("bash '" + Qt.resolvedUrl("../scripts/win11-cava-runner.sh").toString().replace("file://", "") + "' start")
            }
        } else {
            cavaProc.exec("bash '" + Qt.resolvedUrl("../scripts/win11-cava-runner.sh").toString().replace("file://", "") + "' stop")
            root.cavaBars = [4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4]
        }
    }

    Component.onDestruction: {
        cavaProc.exec("bash '" + Qt.resolvedUrl("../scripts/win11-cava-runner.sh").toString().replace("file://", "") + "' stop")
    }

    Timer {
        interval: 45
        running: root.expanded && root.cfgShowPlayer && root.cfgShowVisualizer
        repeat: true
        onTriggered: cavaProc.exec("cat /tmp/win11_cava_frame_$(id -u).txt 2>/dev/null || true")
    }

    toolTipMainText: activeSink ? (activeSink.description || "Звук") : "Звук"
    toolTipSubText: isMuted ? "Звук отключён (Нажмите колёсико для включения)" : ("Громкость: " + volumePercent + "%")

    compactRepresentation: MouseArea {
        id: panelIconArea
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton
        cursorShape: Qt.PointingHandCursor

        Layout.minimumWidth: 28
        Layout.preferredWidth: 28
        Layout.fillHeight: true

        onClicked: mouse => {
            if (mouse.button === Qt.MiddleButton && root.activeSink) {
                root.activeSink.muted = !root.activeSink.muted
                root.triggerHud()
            } else {
                root.expanded = !root.expanded
            }
        }

        property int wheelAcc: 0
        onWheel: wheel => {
            wheelAcc += wheel.angleDelta.y
            while (wheelAcc >= 120) {
                wheelAcc -= 120
                root.stepVolume(root.cfgWheelStep)
            }
            while (wheelAcc <= -120) {
                wheelAcc += 120
                root.stepVolume(-root.cfgWheelStep)
            }
        }

        Rectangle {
            anchors.fill: parent
            anchors.topMargin: 4
            anchors.bottomMargin: 4
            radius: 5
            color: (panelIconArea.containsMouse || root.expanded)
                   ? Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.08)
                   : "transparent"
            border.width: (panelIconArea.containsMouse || root.expanded) ? 1 : 0
            border.color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.14)

            Behavior on color {
                ColorAnimation { duration: 120 }
            }
        }

        Kirigami.Icon {
            anchors.centerIn: parent
            width: 18
            height: 18
            source: root.volumeIconName
            color: Kirigami.Theme.textColor
        }
    }

    fullRepresentation: PlasmaExtras.Representation {
        Layout.minimumWidth: 345
        Layout.preferredWidth: 345
        Layout.minimumHeight: mainCol.implicitHeight + 24
        Layout.preferredHeight: Layout.minimumHeight

        ColumnLayout {
            id: mainCol
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 12
            spacing: 10

            // 1. Мини-плеер MPRIS с плавным визуализатором cava на фоне
            Rectangle {
                visible: root.cfgShowPlayer && mprisModel.currentPlayer !== null && (mprisModel.currentPlayer.track || "") !== ""
                Layout.fillWidth: true
                height: 76
                radius: 8
                clip: true
                color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.06)
                border.width: 1
                border.color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.1)

                // Столбики живого аудиовизуализатора внутри карточки плеера
                Row {
                    visible: root.cfgShowVisualizer
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    anchors.leftMargin: 8
                    anchors.rightMargin: 8
                    anchors.bottomMargin: 4
                    height: parent.height - 12
                    spacing: 4
                    opacity: 0.28

                    Repeater {
                        model: 24
                        delegate: Rectangle {
                            width: Math.max(3, (parent.width - (23 * 4)) / 24)
                            height: Math.max(4, (root.cavaBars[index] / 100.0) * parent.height)
                            anchors.bottom: parent.bottom
                            radius: 2
                            color: Kirigami.Theme.highlightColor

                            Behavior on height {
                                NumberAnimation { duration: 75; easing.type: Easing.OutCubic }
                            }
                        }
                    }
                }

                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 10

                    MouseArea {
                        width: 52
                        height: 52
                        cursorShape: mprisModel.rowCount() > 1 ? Qt.PointingHandCursor : Qt.ArrowCursor
                        onClicked: {
                            if (mprisModel.rowCount() > 1) {
                                mprisModel.currentIndex = (mprisModel.currentIndex + 1) % mprisModel.rowCount()
                            }
                        }

                        PlasmaComponents.ToolTip {
                            visible: parent.containsMouse && mprisModel.rowCount() > 1
                            text: "Нажмите, чтобы переключить плеер (" + (mprisModel.currentIndex + 1) + "/" + mprisModel.rowCount() + ")"
                        }

                        Rectangle {
                            anchors.fill: parent
                            radius: 6
                            clip: true
                            color: Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.2)

                            Image {
                                id: coverImg
                                anchors.fill: parent
                                source: mprisModel.currentPlayer ? (mprisModel.currentPlayer.artUrl || "") : ""
                                fillMode: Image.PreserveAspectCrop
                                visible: status === Image.Ready
                            }

                            Kirigami.Icon {
                                anchors.centerIn: parent
                                width: 24
                                height: 24
                                source: "media-playback-start"
                                visible: !coverImg.visible
                            }

                            Rectangle {
                                visible: mprisModel.rowCount() > 1
                                anchors.right: parent.right
                                anchors.bottom: parent.bottom
                                anchors.margins: 2
                                width: 22
                                height: 13
                                radius: 4
                                color: Qt.rgba(0, 0, 0, 0.72)

                                PlasmaComponents.Label {
                                    anchors.centerIn: parent
                                    text: (mprisModel.currentIndex + 1) + "/" + mprisModel.rowCount()
                                    font.pixelSize: 8
                                    color: "white"
                                }
                            }
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2

                        PlasmaComponents.Label {
                            Layout.fillWidth: true
                            text: mprisModel.currentPlayer ? (mprisModel.currentPlayer.track || "Без названия") : ""
                            font.pixelSize: 12
                            font.bold: true
                            elide: Text.ElideRight
                        }

                        PlasmaComponents.Label {
                            Layout.fillWidth: true
                            text: mprisModel.currentPlayer ? (mprisModel.currentPlayer.artist || mprisModel.currentPlayer.identity || "") : ""
                            font.pixelSize: 11
                            opacity: 0.75
                            elide: Text.ElideRight
                        }
                    }

                    RowLayout {
                        spacing: 2

                        PlasmaComponents.ToolButton {
                            icon.name: "media-skip-backward"
                            enabled: mprisModel.currentPlayer ? mprisModel.currentPlayer.canGoPrevious : false
                            onClicked: if (mprisModel.currentPlayer) mprisModel.currentPlayer.previous()
                        }

                        PlasmaComponents.ToolButton {
                            icon.name: (mprisModel.currentPlayer && mprisModel.currentPlayer.playbackStatus === Mpris.PlaybackStatus.Playing)
                                       ? "media-playback-pause" : "media-playback-start"
                            onClicked: if (mprisModel.currentPlayer) mprisModel.currentPlayer.playPause()
                        }

                        PlasmaComponents.ToolButton {
                            icon.name: "media-skip-forward"
                            enabled: mprisModel.currentPlayer ? mprisModel.currentPlayer.canGoNext : false
                            onClicked: if (mprisModel.currentPlayer) mprisModel.currentPlayer.next()
                        }
                    }
                }
            }

            // 2. Устройство вывода + Главная громкость
            Rectangle {
                Layout.fillWidth: true
                height: outputCol.implicitHeight + 16
                radius: 8
                color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.05)
                border.width: 1
                border.color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.08)

                ColumnLayout {
                    id: outputCol
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 8
                    spacing: 8

                    QQC2.ComboBox {
                        id: deviceCombo
                        Layout.fillWidth: true
                        model: sinkModel
                        textRole: "Description"
                        currentIndex: root.activeSinkIndex
                        onActivated: idx => {
                            const indexObj = sinkModel.index(idx, 0)
                            const pulseObj = sinkModel.data(indexObj, sinkModel.role("PulseObject"))
                            if (pulseObj) {
                                pulseObj.default = true
                                root.refreshDevices()
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        PlasmaComponents.ToolButton {
                            icon.name: root.volumeIconName
                            onClicked: if (root.activeSink) root.activeSink.muted = !root.activeSink.muted
                        }

                        QQC2.Slider {
                            id: masterSlider
                            Layout.fillWidth: true
                            from: 0
                            to: 100
                            stepSize: 1
                            value: root.volumePercent
                            onMoved: root.setSinkVolumePercent(value)
                        }

                        PlasmaComponents.Label {
                            Layout.minimumWidth: 34
                            horizontalAlignment: Text.AlignRight
                            text: root.volumePercent + "%"
                            font.pixelSize: 12
                            opacity: 0.85
                        }
                    }
                }
            }

            // 3. Микрофон (устройство записи)
            Rectangle {
                visible: root.cfgShowMic && root.activeSource !== null
                Layout.fillWidth: true
                height: micCol.implicitHeight + 12
                radius: 8
                color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.04)
                border.width: 1
                border.color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.07)

                ColumnLayout {
                    id: micCol
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 8
                    spacing: 4

                    PlasmaComponents.Label {
                        Layout.fillWidth: true
                        text: root.activeSource ? ("Микрофон: " + (root.activeSource.description || "Вход")) : "Микрофон"
                        font.pixelSize: 11
                        opacity: 0.7
                        elide: Text.ElideRight
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        PlasmaComponents.ToolButton {
                            icon.name: root.isMicMuted ? "audio-input-microphone-muted" : "audio-input-microphone"
                            onClicked: if (root.activeSource) root.activeSource.muted = !root.activeSource.muted
                        }

                        QQC2.Slider {
                            Layout.fillWidth: true
                            from: 0
                            to: 100
                            stepSize: 1
                            value: root.micPercent
                            onMoved: root.setSourceVolumePercent(value)
                        }

                        PlasmaComponents.Label {
                            Layout.minimumWidth: 34
                            horizontalAlignment: Text.AlignRight
                            text: root.micPercent + "%"
                            font.pixelSize: 11
                            opacity: 0.8
                        }
                    }
                }
            }

            // 4. Микшер по приложениям
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 6
                visible: sinkInputModel.rowCount() > 0

                PlasmaComponents.Label {
                    text: "Микшер громкости приложений"
                    font.pixelSize: 11
                    opacity: 0.65
                }

                Repeater {
                    model: sinkInputModel

                    delegate: Rectangle {
                        Layout.fillWidth: true
                        height: 44
                        radius: 7
                        color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.04)

                        readonly property var streamObj: model.PulseObject
                        readonly property int appPct: streamObj ? Math.round((streamObj.volume / root.normVol) * 100) : 0

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 8
                            anchors.rightMargin: 8
                            spacing: 8

                            Kirigami.Icon {
                                width: 18
                                height: 18
                                source: (streamObj && streamObj.iconName) ? streamObj.iconName : "audio-x-generic"
                            }

                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 1

                                RowLayout {
                                    Layout.fillWidth: true
                                    PlasmaComponents.Label {
                                        Layout.fillWidth: true
                                        text: streamObj ? (streamObj.name || "Приложение") : "Приложение"
                                        font.pixelSize: 11
                                        elide: Text.ElideRight
                                    }
                                    PlasmaComponents.Label {
                                        text: appPct + "%"
                                        font.pixelSize: 10
                                        opacity: 0.7
                                    }
                                }

                                QQC2.Slider {
                                    Layout.fillWidth: true
                                    from: 0
                                    to: 100
                                    stepSize: 1
                                    value: appPct
                                    onMoved: {
                                        if (streamObj) {
                                            streamObj.volume = Math.round((value / 100) * root.normVol)
                                            if (value > 0 && streamObj.muted) streamObj.muted = false
                                        }
                                    }
                                }
                            }

                            PlasmaComponents.ToolButton {
                                icon.name: (streamObj && streamObj.muted) ? "audio-volume-muted" : "audio-volume-high"
                                onClicked: if (streamObj) streamObj.muted = !streamObj.muted
                            }
                        }
                    }
                }
            }
        }
    }
}
