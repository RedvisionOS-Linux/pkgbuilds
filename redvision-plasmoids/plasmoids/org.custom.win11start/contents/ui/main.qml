import QtQuick
import QtCore
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.plasma.plasmoid
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.extras as PlasmaExtras
import org.kde.plasma.plasma5support as Plasma5Support
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root

    preferredRepresentation: compactRepresentation

    property var allApps: []
    property bool showAllApps: false
    property string searchQuery: ""
    property string selectedCategory: "Все"
    property string hoverHint: ""
    property string currentUserName: "User"

    property int dragFromIndex: -1
    property int dragHoverIndex: -1

    readonly property string appsScriptPath: Qt.resolvedUrl("../scripts/win11-start-apps.py").toString().replace("file://", "")
    readonly property string defaultStartIcon: Qt.resolvedUrl("redvision.svg").toString()

    readonly property int currentPreset: Plasmoid.configuration.layoutPreset
    readonly property string presetTitle: {
        if (currentPreset === 1) return "Windows 10 (Плитки)"
        if (currentPreset === 2) return "Компактный (Категории)"
        if (currentPreset === 3) return "Минималистичный"
        return "Windows 11"
    }

    readonly property var pinnedIds: {
        const raw = Plasmoid.configuration.pinnedIds || ""
        return raw.length > 0 ? raw.split(",").filter(s => s.length > 0) : []
    }

    readonly property var pinnedApps: {
        let res = []
        for (let j = 0; j < pinnedIds.length; j++) {
            const target = pinnedIds[j]
            for (let i = 0; i < allApps.length; i++) {
                if (allApps[i].id === target) {
                    res.push(allApps[i])
                    break
                }
            }
        }
        return res
    }

    readonly property var filteredApps: {
        const q = searchQuery.trim().toLowerCase()
        let res = []
        for (let i = 0; i < allApps.length; i++) {
            const app = allApps[i]
            if (q.length > 0) {
                if (app.name.toLowerCase().indexOf(q) !== -1 || app.id.toLowerCase().indexOf(q) !== -1) {
                    res.push(app)
                }
            } else {
                if (currentPreset === 2 && selectedCategory !== "Все" && app.category !== selectedCategory) {
                    continue
                }
                res.push(app)
            }
        }
        return res
    }

    readonly property var categoriesList: {
        let cats = ["Все"]
        for (let i = 0; i < allApps.length; i++) {
            const c = allApps[i].category
            if (c && cats.indexOf(c) === -1) cats.push(c)
        }
        return cats
    }

    function reloadApps() {
        appLoader.connectSource("python3 '" + appsScriptPath + "' --ts=" + Date.now())
    }

    function savePinned(list) {
        Plasmoid.configuration.pinnedIds = list.join(",")
    }

    function togglePin(appId) {
        let list = pinnedIds.slice()
        const idx = list.indexOf(appId)
        if (idx === -1) list.push(appId)
        else list.splice(idx, 1)
        savePinned(list)
    }

    function movePinned(fromIdx, toIdx) {
        if (fromIdx === toIdx || fromIdx < 0 || toIdx < 0) return
        let list = pinnedIds.slice()
        if (fromIdx >= list.length || toIdx >= list.length) return
        const item = list.splice(fromIdx, 1)[0]
        list.splice(toIdx, 0, item)
        savePinned(list)
    }

    function launchApp(appObj) {
        if (!appObj) return
        runner.exec("gio launch '" + appObj.desktopPath.replace(/'/g, "'\\''") + "' >/dev/null 2>&1 &")
        root.expanded = false
    }

    function cyclePreset() {
        Plasmoid.configuration.layoutPreset = (currentPreset + 1) % 4
        showAllApps = false
    }

    Plasma5Support.DataSource {
        id: appLoader
        engine: "executable"
        connectedSources: []
        onNewData: (sourceName, data) => {
            disconnectSource(sourceName)
            if (data.stdout) {
                try {
                    const parsed = JSON.parse(data.stdout)
                    root.allApps = parsed
                    if ((Plasmoid.configuration.pinnedIds || "") === "" && parsed.length > 0) {
                        const defaults = [
                            "firefox.desktop", "org.ayugram.desktop.desktop", "com.ayugram.desktop.desktop",
                            "discord.desktop", "steam.desktop", "org.kde.dolphin.desktop",
                            "org.kde.konsole.desktop", "systemsettings.desktop", "org.kde.kate.desktop",
                            "org.kde.gwenview.desktop", "org.kde.spectacle.desktop"
                        ]
                        let initial = []
                        for (let d = 0; d < defaults.length; d++) {
                            for (let a = 0; a < parsed.length; a++) {
                                if (parsed[a].id === defaults[d] && initial.indexOf(defaults[d]) === -1) {
                                    initial.push(defaults[d])
                                }
                            }
                        }
                        if (initial.length === 0) {
                            for (let k = 0; k < Math.min(12, parsed.length); k++) {
                                initial.push(parsed[k].id)
                            }
                        }
                        root.savePinned(initial)
                    }
                } catch (e) {}
            }
        }
        Component.onCompleted: root.reloadApps()
    }

    Plasma5Support.DataSource {
        id: userInfoLoader
        engine: "executable"
        connectedSources: ["whoami"]
        onNewData: (sourceName, data) => {
            disconnectSource(sourceName)
            if (data.stdout && data.stdout.trim() !== "") {
                root.currentUserName = data.stdout.trim()
            }
        }
    }

    Plasma5Support.DataSource {
        id: runner
        engine: "executable"
        connectedSources: []
        onNewData: (sourceName, data) => disconnectSource(sourceName)
        function exec(cmd) {
            connectSource(cmd)
        }
    }

    onExpandedChanged: {
        hoverHint = ""
        if (expanded) {
            searchQuery = ""
            showAllApps = false
            searchField.forceActiveFocus()
            root.reloadApps()
        }
    }

    compactRepresentation: MouseArea {
        id: startBtnArea
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.expanded = !root.expanded

        Layout.minimumWidth: 38
        Layout.preferredWidth: 38
        Layout.fillHeight: true

        Rectangle {
            anchors.fill: parent
            anchors.margins: 4
            radius: 6
            color: (startBtnArea.containsMouse || root.expanded)
                   ? Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, root.expanded ? 0.24 : 0.14)
                   : "transparent"
            border.width: (startBtnArea.containsMouse || root.expanded) ? 1 : 0
            border.color: Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.5)

            Behavior on color {
                ColorAnimation { duration: 120 }
            }
        }

        Kirigami.Icon {
            anchors.centerIn: parent
            width: 22
            height: 22
            scale: startBtnArea.pressed ? 0.9 : 1.0
            source: Plasmoid.configuration.buttonIcon || root.defaultStartIcon

            Behavior on scale {
                NumberAnimation { duration: 100 }
            }
        }
    }

    fullRepresentation: PlasmaExtras.Representation {
        Layout.minimumWidth: root.currentPreset === 3 ? 460 : 560
        Layout.preferredWidth: Layout.minimumWidth
        Layout.minimumHeight: root.currentPreset === 3 ? 420 : 540
        Layout.preferredHeight: Layout.minimumHeight

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 16
            spacing: 12

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                QQC2.TextField {
                    id: searchField
                    Layout.fillWidth: true
                    placeholderText: "Поиск приложений (Enter — запустить первый результат)..."
                    text: root.searchQuery
                    leftPadding: 32
                    onTextChanged: root.searchQuery = text
                    Keys.onReturnPressed: {
                        if (root.filteredApps.length > 0) {
                            root.launchApp(root.filteredApps[0])
                        }
                    }
                    Keys.onEnterPressed: {
                        if (root.filteredApps.length > 0) {
                            root.launchApp(root.filteredApps[0])
                        }
                    }

                    Kirigami.Icon {
                        anchors.left: parent.left
                        anchors.leftMargin: 9
                        anchors.verticalCenter: parent.verticalCenter
                        width: 15
                        height: 15
                        source: "search"
                        opacity: 0.7
                    }
                }

                QQC2.ToolButton {
                    id: presetBtn
                    icon.name: "view-grid"
                    hoverEnabled: true
                    onHoveredChanged: root.hoverHint = hovered ? ("Пресет макета: " + root.presetTitle) : ""
                    onClicked: root.cyclePreset()
                }
            }

            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true

                // ПРЕСЕТ 0 и 3: Windows 11 / Минималистичный
                ColumnLayout {
                    anchors.fill: parent
                    visible: root.currentPreset === 0 || root.currentPreset === 3
                    spacing: 10

                    RowLayout {
                        Layout.fillWidth: true
                        visible: root.searchQuery.trim() === ""

                        PlasmaComponents.Label {
                            text: root.showAllApps ? "Все приложения (" + root.allApps.length + ")" : "Закреплённые"
                            font.pixelSize: 13
                            font.bold: true
                        }

                        Item { Layout.fillWidth: true }

                        QQC2.Button {
                            visible: root.currentPreset === 0
                            text: root.showAllApps ? "< Назад" : "Все приложения >"
                            flat: true
                            onClicked: root.showAllApps = !root.showAllApps
                        }
                    }

                    Flickable {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        visible: root.searchQuery.trim() === "" && !root.showAllApps
                        contentHeight: Math.ceil(root.pinnedApps.length / 6) * 86
                        interactive: root.dragFromIndex === -1
                        clip: true

                        Item {
                            id: pinnedGridArea
                            width: parent.width
                            height: Math.max(parent.height, Math.ceil(root.pinnedApps.length / 6) * 86)

                            readonly property int cols: 6
                            readonly property real cellW: width / cols
                            readonly property real cellH: 84

                            Repeater {
                                model: root.pinnedApps

                                delegate: Item {
                                    id: pinCard
                                    width: pinnedGridArea.cellW - 4
                                    height: pinnedGridArea.cellH - 4
                                    z: isDragging ? 999 : 1

                                    readonly property int realIdx: index
                                    readonly property bool isDragging: root.dragFromIndex === realIdx

                                    readonly property int visIdx: {
                                        if (root.dragFromIndex === -1 || root.dragHoverIndex === -1 || isDragging) return realIdx
                                        if (root.dragFromIndex < root.dragHoverIndex) {
                                            if (realIdx > root.dragFromIndex && realIdx <= root.dragHoverIndex) return realIdx - 1
                                        } else if (root.dragFromIndex > root.dragHoverIndex) {
                                            if (realIdx >= root.dragHoverIndex && realIdx < root.dragFromIndex) return realIdx + 1
                                        }
                                        return realIdx
                                    }

                                    readonly property real homeX: (visIdx % pinnedGridArea.cols) * pinnedGridArea.cellW + 2
                                    readonly property real homeY: Math.floor(visIdx / pinnedGridArea.cols) * pinnedGridArea.cellH + 2

                                    property real dragX: homeX
                                    property real dragY: homeY

                                    x: isDragging ? dragX : homeX
                                    y: isDragging ? dragY : homeY

                                    Behavior on x {
                                        enabled: !pinCard.isDragging
                                        NumberAnimation { duration: 180; easing.type: Easing.OutCubic }
                                    }
                                    Behavior on y {
                                        enabled: !pinCard.isDragging
                                        NumberAnimation { duration: 180; easing.type: Easing.OutCubic }
                                    }

                                    Rectangle {
                                        anchors.fill: parent
                                        radius: 8
                                        color: pinCard.isDragging
                                               ? Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.25)
                                               : (pinMouse.containsMouse
                                                  ? Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.08)
                                                  : "transparent")
                                        border.width: pinCard.isDragging ? 1 : 0
                                        border.color: Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.75)
                                    }

                                    ColumnLayout {
                                        anchors.fill: parent
                                        anchors.margins: 6
                                        spacing: 4

                                        Kirigami.Icon {
                                            Layout.alignment: Qt.AlignHCenter
                                            width: 32
                                            height: 32
                                            source: modelData.icon
                                        }

                                        PlasmaComponents.Label {
                                            Layout.fillWidth: true
                                            horizontalAlignment: Text.AlignHCenter
                                            text: modelData.name
                                            font.pixelSize: 11
                                            elide: Text.ElideRight
                                        }
                                    }

                                    MouseArea {
                                        id: pinMouse
                                        preventStealing: root.dragFromIndex !== -1
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        acceptedButtons: Qt.LeftButton | Qt.RightButton
                                        cursorShape: pinCard.isDragging ? Qt.ClosedHandCursor : Qt.PointingHandCursor

                                        property real px: 0
                                        property real py: 0

                                        onEntered: root.hoverHint = modelData.name + " (ПКМ — открепить, ЛКМ и тянуть — переместить)"
                                        onExited: if (root.hoverHint.indexOf(modelData.name) === 0) root.hoverHint = ""

                                        onPressed: mouse => {
                                            px = mouse.x
                                            py = mouse.y
                                        }

                                        onPositionChanged: mouse => {
                                            if (!(pressedButtons & Qt.LeftButton)) return
                                            if (root.dragFromIndex === -1 && (Math.abs(mouse.x - px) > 6 || Math.abs(mouse.y - py) > 6)) {
                                                root.dragFromIndex = pinCard.realIdx
                                                root.dragHoverIndex = pinCard.realIdx
                                            }
                                            if (!pinCard.isDragging) return

                                            const p = pinCard.mapToItem(pinnedGridArea, mouse.x, mouse.y)
                                            pinCard.dragX = Math.max(0, Math.min(pinnedGridArea.width - pinCard.width, p.x - px))
                                            pinCard.dragY = Math.max(0, Math.min(pinnedGridArea.height - pinCard.height, p.y - py))

                                            const col = Math.max(0, Math.min(pinnedGridArea.cols - 1, Math.floor(p.x / pinnedGridArea.cellW)))
                                            const row = Math.max(0, Math.floor(p.y / pinnedGridArea.cellH))
                                            const idx = Math.max(0, Math.min(root.pinnedApps.length - 1, row * pinnedGridArea.cols + col))
                                            if (idx !== root.dragHoverIndex) {
                                                root.dragHoverIndex = idx
                                            }
                                        }

                                        onReleased: mouse => {
                                            if (pinCard.isDragging) {
                                                const f = root.dragFromIndex
                                                const t = root.dragHoverIndex
                                                root.dragFromIndex = -1
                                                root.dragHoverIndex = -1
                                                if (f !== t) root.movePinned(f, t)
                                            } else if (mouse.button === Qt.RightButton) {
                                                root.togglePin(modelData.id)
                                            } else if (mouse.button === Qt.LeftButton) {
                                                root.launchApp(modelData)
                                            }
                                        }

                                        onCanceled: {
                                            root.dragFromIndex = -1
                                            root.dragHoverIndex = -1
                                        }
                                    }
                                }
                            }
                        }
                    }

                    ListView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        visible: root.searchQuery.trim() !== "" || root.showAllApps
                        clip: true
                        spacing: 2
                        model: root.filteredApps

                        delegate: Rectangle {
                            width: ListView.view.width
                            height: 38
                            radius: 6
                            color: (index === 0 && root.searchQuery.trim() !== "")
                                   ? Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.22)
                                   : (listMouse.containsMouse
                                      ? Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.08)
                                      : "transparent")

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 8
                                anchors.rightMargin: 8
                                spacing: 10

                                Kirigami.Icon {
                                    width: 22
                                    height: 22
                                    source: modelData.icon
                                }

                                PlasmaComponents.Label {
                                    Layout.fillWidth: true
                                    text: modelData.name
                                    font.pixelSize: 12
                                    elide: Text.ElideRight
                                }

                                PlasmaComponents.Label {
                                    visible: root.pinnedIds.indexOf(modelData.id) !== -1
                                    text: "Закреплено"
                                    font.pixelSize: 10
                                    opacity: 0.55
                                }
                            }

                            MouseArea {
                                id: listMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                acceptedButtons: Qt.LeftButton | Qt.RightButton
                                cursorShape: Qt.PointingHandCursor
                                onEntered: root.hoverHint = modelData.name + " (ПКМ — закрепить/открепить)"
                                onExited: if (root.hoverHint.indexOf(modelData.name) === 0) root.hoverHint = ""
                                onClicked: mouse => {
                                    if (mouse.button === Qt.RightButton) root.togglePin(modelData.id)
                                    else root.launchApp(modelData)
                                }
                            }
                        }
                    }
                }

                // ПРЕСЕТ 1: Windows 10
                RowLayout {
                    anchors.fill: parent
                    visible: root.currentPreset === 1
                    spacing: 12

                    ListView {
                        Layout.preferredWidth: 210
                        Layout.fillHeight: true
                        clip: true
                        spacing: 2
                        model: root.filteredApps

                        delegate: Rectangle {
                            width: ListView.view.width
                            height: 34
                            radius: 5
                            color: w10ListMouse.containsMouse
                                   ? Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.08)
                                   : "transparent"

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 6
                                anchors.rightMargin: 6
                                spacing: 8

                                Kirigami.Icon {
                                    width: 18
                                    height: 18
                                    source: modelData.icon
                                }
                                PlasmaComponents.Label {
                                    Layout.fillWidth: true
                                    text: modelData.name
                                    font.pixelSize: 11
                                    elide: Text.ElideRight
                                }
                            }

                            MouseArea {
                                id: w10ListMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                acceptedButtons: Qt.LeftButton | Qt.RightButton
                                onClicked: mouse => {
                                    if (mouse.button === Qt.RightButton) root.togglePin(modelData.id)
                                    else root.launchApp(modelData)
                                }
                            }
                        }
                    }

                    GridView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        cellWidth: width / 3
                        cellHeight: 86
                        model: root.pinnedApps

                        delegate: Item {
                            width: GridView.view.cellWidth
                            height: GridView.view.cellHeight

                            Rectangle {
                                anchors.fill: parent
                                anchors.margins: 3
                                radius: 6
                                color: Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, tileMouse.containsMouse ? 0.34 : 0.2)
                                border.width: 1
                                border.color: Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.5)

                                ColumnLayout {
                                    anchors.fill: parent
                                    anchors.margins: 6
                                    spacing: 4

                                    Kirigami.Icon {
                                        Layout.alignment: Qt.AlignHCenter
                                        width: 28
                                        height: 28
                                        source: modelData.icon
                                    }
                                    PlasmaComponents.Label {
                                        Layout.fillWidth: true
                                        horizontalAlignment: Text.AlignHCenter
                                        text: modelData.name
                                        font.pixelSize: 10
                                        elide: Text.ElideRight
                                    }
                                }

                                MouseArea {
                                    id: tileMouse
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    acceptedButtons: Qt.LeftButton | Qt.RightButton
                                    onClicked: mouse => {
                                        if (mouse.button === Qt.RightButton) root.togglePin(modelData.id)
                                        else root.launchApp(modelData)
                                    }
                                }
                            }
                        }
                    }
                }

                // ПРЕСЕТ 2: Компактный (Категории)
                RowLayout {
                    anchors.fill: parent
                    visible: root.currentPreset === 2
                    spacing: 10

                    ListView {
                        Layout.preferredWidth: 155
                        Layout.fillHeight: true
                        clip: true
                        spacing: 3
                        model: root.categoriesList

                        delegate: Rectangle {
                            width: ListView.view.width
                            height: 34
                            radius: 6
                            color: root.selectedCategory === modelData
                                   ? Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.25)
                                   : (catMouse.containsMouse
                                      ? Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.08)
                                      : "transparent")

                            PlasmaComponents.Label {
                                anchors.verticalCenter: parent.verticalCenter
                                anchors.left: parent.left
                                anchors.leftMargin: 10
                                text: modelData
                                font.pixelSize: 12
                                font.bold: root.selectedCategory === modelData
                            }

                            MouseArea {
                                id: catMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                onClicked: root.selectedCategory = modelData
                            }
                        }
                    }

                    Rectangle {
                        width: 1
                        Layout.fillHeight: true
                        color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.1)
                    }

                    ListView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 2
                        model: root.filteredApps

                        delegate: Rectangle {
                            width: ListView.view.width
                            height: 36
                            radius: 6
                            color: catAppMouse.containsMouse
                                   ? Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.08)
                                   : "transparent"

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 8
                                anchors.rightMargin: 8
                                spacing: 8

                                Kirigami.Icon {
                                    width: 20
                                    height: 20
                                    source: modelData.icon
                                }
                                PlasmaComponents.Label {
                                    Layout.fillWidth: true
                                    text: modelData.name
                                    font.pixelSize: 12
                                    elide: Text.ElideRight
                                }
                            }

                            MouseArea {
                                id: catAppMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                acceptedButtons: Qt.LeftButton | Qt.RightButton
                                onClicked: mouse => {
                                    if (mouse.button === Qt.RightButton) root.togglePin(modelData.id)
                                    else root.launchApp(modelData)
                                }
                            }
                        }
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                height: 22
                radius: 5
                visible: root.hoverHint !== ""
                color: Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.14)

                PlasmaComponents.Label {
                    anchors.centerIn: parent
                    text: root.hoverHint
                    font.pixelSize: 11
                    elide: Text.ElideRight
                }
            }

            Rectangle {
                visible: root.currentPreset !== 3
                Layout.fillWidth: true
                height: 46
                radius: 8
                color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.05)
                border.width: 1
                border.color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.08)

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 10
                    anchors.rightMargin: 8
                    spacing: 4

                    Rectangle {
                        width: 28
                        height: 28
                        radius: 14
                        clip: true
                        color: Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.25)

                        Image {
                            id: userAvatarImg
                            anchors.fill: parent
                            source: "file://" + StandardPaths.writableLocation(StandardPaths.HomeLocation).toString().replace("file://", "") + "/.face.icon"
                            fillMode: Image.PreserveAspectCrop
                            visible: status === Image.Ready
                        }

                        Kirigami.Icon {
                            anchors.centerIn: parent
                            width: 16
                            height: 16
                            source: "user-identity"
                            visible: userAvatarImg.status !== Image.Ready
                        }
                    }

                    PlasmaComponents.Label {
                        text: root.currentUserName
                        font.pixelSize: 12
                        font.bold: true
                        leftPadding: 4
                    }

                    Item { Layout.fillWidth: true }

                    QQC2.ToolButton {
                        icon.name: "user-home"
                        hoverEnabled: true
                        onHoveredChanged: root.hoverHint = hovered ? "Домашняя папка" : ""
                        onClicked: {
                            runner.exec("xdg-open \"$HOME\" >/dev/null 2>&1 &")
                            root.expanded = false
                        }
                    }

                    QQC2.ToolButton {
                        icon.name: "folder-downloads"
                        hoverEnabled: true
                        onHoveredChanged: root.hoverHint = hovered ? "Загрузки" : ""
                        onClicked: {
                            runner.exec("xdg-open \"$HOME/Downloads\" >/dev/null 2>&1 &")
                            root.expanded = false
                        }
                    }

                    QQC2.ToolButton {
                        icon.name: "folder-documents"
                        hoverEnabled: true
                        onHoveredChanged: root.hoverHint = hovered ? "Документы" : ""
                        onClicked: {
                            runner.exec("xdg-open \"$HOME/Documents\" >/dev/null 2>&1 &")
                            root.expanded = false
                        }
                    }

                    QQC2.ToolButton {
                        icon.name: "configure"
                        hoverEnabled: true
                        onHoveredChanged: root.hoverHint = hovered ? "Параметры системы" : ""
                        onClicked: {
                            runner.exec("systemsettings >/dev/null 2>&1 &")
                            root.expanded = false
                        }
                    }

                    Rectangle {
                        width: 1
                        height: 20
                        color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.15)
                    }

                    QQC2.ToolButton {
                        icon.name: "system-lock-screen"
                        hoverEnabled: true
                        onHoveredChanged: root.hoverHint = hovered ? "Блокировка экрана" : ""
                        onClicked: {
                            runner.exec("loginctl lock-session >/dev/null 2>&1 &")
                            root.expanded = false
                        }
                    }

                    QQC2.ToolButton {
                        icon.name: "system-reboot"
                        hoverEnabled: true
                        onHoveredChanged: root.hoverHint = hovered ? "Перезагрузка" : ""
                        onClicked: runner.exec("systemctl reboot")
                    }

                    QQC2.ToolButton {
                        icon.name: "system-shutdown"
                        hoverEnabled: true
                        onHoveredChanged: root.hoverHint = hovered ? "Завершение работы" : ""
                        onClicked: runner.exec("systemctl poweroff")
                    }
                }
            }
        }
    }
}
