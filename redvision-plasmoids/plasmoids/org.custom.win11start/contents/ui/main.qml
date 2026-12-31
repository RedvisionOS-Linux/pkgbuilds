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
    property bool dragIntoFolder: false
    property int openFolderIndex: -1
    property int folderDragFrom: -1
    property int folderDragHover: -1

    readonly property string appsScriptPath: decodeURIComponent(Qt.resolvedUrl("../scripts/win11-start-apps.py").toString().replace("file://", ""))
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

    function findAppById(targetId) {
        for (let i = 0; i < allApps.length; i++) {
            if (allApps[i].id === targetId) return allApps[i]
        }
        return null
    }

    readonly property var pinnedApps: {
        let res = []
        for (let j = 0; j < pinnedIds.length; j++) {
            const raw = pinnedIds[j]
            if (raw.indexOf("folder:") === 0) {
                const rest = raw.substring(7)
                const sep = rest.indexOf(":")
                const fName = sep !== -1 ? rest.substring(0, sep) : "Папка"
                const idsStr = sep !== -1 ? rest.substring(sep + 1) : ""
                const subIds = idsStr.length > 0 ? idsStr.split("|") : new Array()
                let children = new Array()
                for (let k = 0; k < subIds.length; k++) {
                    const found = findAppById(subIds[k])
                    if (found) children.push(found)
                }
                if (children.length > 0) {
                    res.push({
                        isFolder: true,
                        id: raw,
                        name: fName,
                        children: children,
                        icon: children[0].icon
                    })
                }
            } else {
                const app = findAppById(raw)
                if (app) {
                    res.push({
                        isFolder: false,
                        id: app.id,
                        name: app.name,
                        icon: app.icon,
                        desktopPath: app.desktopPath,
                        category: app.category
                    })
                }
            }
        }
        return res
    }

    function createOrAddFolder(fromIdx, toIdx) {
        if (fromIdx === toIdx || fromIdx < 0 || toIdx < 0) return
        let list = pinnedIds.slice()
        if (fromIdx >= list.length || toIdx >= list.length) return
        const srcRaw = list[fromIdx]
        const dstRaw = list[toIdx]
        if (srcRaw.indexOf("folder:") === 0) {
            movePinned(fromIdx, toIdx)
            return
        }
        if (dstRaw.indexOf("folder:") === 0) {
            const rest = dstRaw.substring(7)
            const sep = rest.indexOf(":")
            const fName = sep !== -1 ? rest.substring(0, sep) : "Папка"
            const ids = (sep !== -1 ? rest.substring(sep + 1) : "").split("|").filter(x => x.length > 0)
            if (ids.indexOf(srcRaw) === -1) ids.push(srcRaw)
            list[toIdx] = "folder:" + fName + ":" + ids.join("|")
            list.splice(fromIdx, 1)
        } else {
            list[toIdx] = "folder:Папка:" + dstRaw + "|" + srcRaw
            list.splice(fromIdx, 1)
        }
        savePinned(list)
    }

    function renameFolder(folderIdx, newName) {
        let list = pinnedIds.slice()
        if (folderIdx < 0 || folderIdx >= list.length) return
        const raw = list[folderIdx]
        if (raw.indexOf("folder:") !== 0) return
        const rest = raw.substring(7)
        const sep = rest.indexOf(":")
        const idsStr = sep !== -1 ? rest.substring(sep + 1) : ""
        const cleanName = newName.trim().replace(/[:,]/g, " ") || "Папка"
        list[folderIdx] = "folder:" + cleanName + ":" + idsStr
        savePinned(list)
    }

    function removeFromFolder(folderIdx, appId) {
        let list = pinnedIds.slice()
        if (folderIdx < 0 || folderIdx >= list.length) return
        const raw = list[folderIdx]
        if (raw.indexOf("folder:") !== 0) return
        const rest = raw.substring(7)
        const sep = rest.indexOf(":")
        const fName = sep !== -1 ? rest.substring(0, sep) : "Папка"
        let ids = (sep !== -1 ? rest.substring(sep + 1) : "").split("|").filter(x => x.length > 0 && x !== appId)
        if (ids.length === 0) {
            list.splice(folderIdx, 1)
            root.openFolderIndex = -1
        } else if (ids.length === 1) {
            list[folderIdx] = ids[0]
            root.openFolderIndex = -1
        } else {
            list[folderIdx] = "folder:" + fName + ":" + ids.join("|")
        }
        if (list.indexOf(appId) === -1) list.push(appId)
        savePinned(list)
    }

    function moveInFolder(folderIdx, fromIdx, toIdx) {
        if (fromIdx === toIdx || fromIdx < 0 || toIdx < 0) return
        let list = pinnedIds.slice()
        if (folderIdx < 0 || folderIdx >= list.length) return
        const raw = list[folderIdx]
        if (raw.indexOf("folder:") !== 0) return
        const rest = raw.substring(7)
        const sep = rest.indexOf(":")
        const fName = sep !== -1 ? rest.substring(0, sep) : "Папка"
        let ids = (sep !== -1 ? rest.substring(sep + 1) : "").split("|").filter(x => x.length > 0)
        if (fromIdx >= ids.length || toIdx >= ids.length) return
        const item = ids.splice(fromIdx, 1)[0]
        ids.splice(toIdx, 0, item)
        list[folderIdx] = "folder:" + fName + ":" + ids.join("|")
        savePinned(list)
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
        if (root.expanded) {
            searchQuery = ""
            showAllApps = false
            root.reloadApps()
        } else {
            root.openFolderIndex = -1
        }
    }

    onOpenFolderIndexChanged: {
        if (openFolderIndex >= 0 && openFolderIndex < pinnedApps.length && pinnedApps[openFolderIndex].isFolder) {
            folderTitleField.text = pinnedApps[openFolderIndex].name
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

                                    readonly property bool isFolderTarget: root.dragIntoFolder && root.dragHoverIndex === realIdx && !isDragging

                                    readonly property int visIdx: {
                                        if (root.dragFromIndex === -1 || root.dragHoverIndex === -1 || isDragging || root.dragIntoFolder) return realIdx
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
                                        color: (pinCard.isDragging || pinCard.isFolderTarget)
                                               ? Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.25)
                                               : (pinMouse.containsMouse
                                                  ? Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.08)
                                                  : "transparent")
                                        border.width: (pinCard.isDragging || pinCard.isFolderTarget) ? 1.5 : 0
                                        border.color: Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.85)
                                    }

                                    ColumnLayout {
                                        anchors.fill: parent
                                        anchors.margins: 6
                                        spacing: 4

                                        Item {
                                            Layout.alignment: Qt.AlignHCenter
                                            width: 36
                                            height: 36

                                            Kirigami.Icon {
                                                anchors.centerIn: parent
                                                width: 32
                                                height: 32
                                                visible: !modelData.isFolder
                                                source: modelData.icon
                                            }

                                            Rectangle {
                                                anchors.fill: parent
                                                radius: 8
                                                visible: modelData.isFolder
                                                color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.12)
                                                border.width: 1
                                                border.color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.18)

                                                Grid {
                                                    anchors.centerIn: parent
                                                    columns: 2
                                                    spacing: 2
                                                    Repeater {
                                                        model: modelData.isFolder ? modelData.children.slice(0, 4) : new Array()
                                                        delegate: Kirigami.Icon {
                                                            width: 13
                                                            height: 13
                                                            source: modelData.icon
                                                        }
                                                    }
                                                }
                                            }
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
                                        preventStealing: true
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        acceptedButtons: Qt.LeftButton | Qt.RightButton
                                        cursorShape: pinCard.isDragging ? Qt.ClosedHandCursor : Qt.PointingHandCursor

                                        property real px: 0
                                        property real py: 0

                                        onEntered: root.hoverHint = modelData.isFolder
                                                   ? (modelData.name + " (ЛКМ — открыть папку, ПКМ — удалить папку)")
                                                   : (modelData.name + " (ПКМ — открепить, перетащить на иконку — создать папку)")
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
                                                root.dragIntoFolder = false
                                            }
                                            if (!pinCard.isDragging) return

                                            const p = pinCard.mapToItem(pinnedGridArea, mouse.x, mouse.y)
                                            pinCard.dragX = Math.max(0, Math.min(pinnedGridArea.width - pinCard.width, p.x - px))
                                            pinCard.dragY = Math.max(0, Math.min(pinnedGridArea.height - pinCard.height, p.y - py))

                                            const col = Math.max(0, Math.min(pinnedGridArea.cols - 1, Math.floor(p.x / pinnedGridArea.cellW)))
                                            const row = Math.max(0, Math.floor(p.y / pinnedGridArea.cellH))
                                            const idx = Math.max(0, Math.min(root.pinnedApps.length - 1, row * pinnedGridArea.cols + col))

                                            const localX = (p.x % pinnedGridArea.cellW) / pinnedGridArea.cellW
                                            const localY = (p.y % pinnedGridArea.cellH) / pinnedGridArea.cellH
                                            const inCenter = idx !== root.dragFromIndex && localX > 0.24 && localX < 0.76 && localY > 0.20 && localY < 0.80

                                            root.dragHoverIndex = idx
                                            root.dragIntoFolder = inCenter
                                        }

                                        onReleased: mouse => {
                                            if (pinCard.isDragging) {
                                                const f = root.dragFromIndex
                                                const t = root.dragHoverIndex
                                                const into = root.dragIntoFolder
                                                root.dragFromIndex = -1
                                                root.dragHoverIndex = -1
                                                root.dragIntoFolder = false
                                                if (f !== t) {
                                                    if (into) root.createOrAddFolder(f, t)
                                                    else root.movePinned(f, t)
                                                }
                                            } else if (mouse.button === Qt.RightButton) {
                                                root.togglePin(modelData.id)
                                            } else if (mouse.button === Qt.LeftButton) {
                                                if (modelData.isFolder) {
                                                    root.openFolderIndex = pinCard.realIdx
                                                } else {
                                                    root.launchApp(modelData)
                                                }
                                            }
                                        }

                                        onCanceled: {
                                            root.dragFromIndex = -1
                                            root.dragIntoFolder = false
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
    
        Rectangle {
            id: folderBackdrop
            anchors.fill: parent
            z: 2000
            visible: root.openFolderIndex >= 0 && root.openFolderIndex < root.pinnedApps.length && root.pinnedApps[root.openFolderIndex].isFolder
            color: Qt.rgba(0, 0, 0, 0.55)
            radius: 12
    
            MouseArea {
                anchors.fill: parent
                onClicked: root.openFolderIndex = -1
            }
    
            Rectangle {
                id: folderModal
                width: Math.min(parent.width - 48, 380)
                height: Math.min(parent.height - 64, 300)
                anchors.centerIn: parent
                radius: 12
                color: Kirigami.Theme.backgroundColor
                border.width: 1
                border.color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.2)
    
                MouseArea { anchors.fill: parent }
    
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 16
                    spacing: 12
    
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
    
                        QQC2.TextField {
                            id: folderTitleField
                            Layout.fillWidth: true
                            font.pixelSize: 15
                            font.bold: true
                            placeholderText: "Название папки"
                            onAccepted: {
                                root.renameFolder(root.openFolderIndex, text)
                                focus = false
                            }
                            onEditingFinished: root.renameFolder(root.openFolderIndex, text)
                        }
    
                        QQC2.ToolButton {
                            icon.name: "window-close"
                            onClicked: root.openFolderIndex = -1
                        }
                    }
    
                    Flickable {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        interactive: root.folderDragFrom === -1
                        contentHeight: folderGridArea.height
    
                        Item {
                            id: folderGridArea
                            width: parent.width
                            readonly property int cols: 3
                            readonly property real cellW: width / cols
                            readonly property real cellH: 82
                            readonly property var itemsList: folderBackdrop.visible ? root.pinnedApps[root.openFolderIndex].children : new Array()
                            height: Math.max(parent.height, Math.ceil(itemsList.length / cols) * cellH)
    
                            Repeater {
                                model: folderGridArea.itemsList
    
                                delegate: Item {
                                    id: fCard
                                    width: folderGridArea.cellW - 4
                                    height: folderGridArea.cellH - 4
                                    z: isDragging ? 999 : 1
    
                                    readonly property int realIdx: index
                                    readonly property bool isDragging: root.folderDragFrom === realIdx
    
                                    readonly property int visIdx: {
                                        if (root.folderDragFrom === -1 || root.folderDragHover === -1 || isDragging) return realIdx
                                        if (root.folderDragFrom < root.folderDragHover) {
                                            if (realIdx > root.folderDragFrom && realIdx <= root.folderDragHover) return realIdx - 1
                                        } else if (root.folderDragFrom > root.folderDragHover) {
                                            if (realIdx >= root.folderDragHover && realIdx < root.folderDragFrom) return realIdx + 1
                                        }
                                        return realIdx
                                    }
    
                                    readonly property real homeX: (visIdx % folderGridArea.cols) * folderGridArea.cellW + 2
                                    readonly property real homeY: Math.floor(visIdx / folderGridArea.cols) * folderGridArea.cellH + 2
                                    property real dragX: homeX
                                    property real dragY: homeY
    
                                    x: isDragging ? dragX : homeX
                                    y: isDragging ? dragY : homeY
    
                                    Behavior on x { enabled: !fCard.isDragging; NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
                                    Behavior on y { enabled: !fCard.isDragging; NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
    
                                    Rectangle {
                                        anchors.fill: parent
                                        radius: 8
                                        color: fCard.isDragging
                                               ? Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.25)
                                               : (fItemMouse.containsMouse
                                                  ? Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.1)
                                                  : "transparent")
                                        border.width: fCard.isDragging ? 1 : 0
                                        border.color: Kirigami.Theme.highlightColor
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
                                        id: fItemMouse
                                        anchors.fill: parent
                                        preventStealing: true
                                        hoverEnabled: true
                                        acceptedButtons: Qt.LeftButton | Qt.RightButton
                                        cursorShape: fCard.isDragging ? Qt.ClosedHandCursor : Qt.PointingHandCursor
                                        property real px: 0
                                        property real py: 0
    
                                        onEntered: root.hoverHint = modelData.name + " (ЛКМ — открыть, тянуть — переместить, ПКМ — вынести из папки)"
                                        onPressed: mouse => { px = mouse.x; py = mouse.y }
    
                                        onPositionChanged: mouse => {
                                            if (!(pressedButtons & Qt.LeftButton)) return
                                            if (root.folderDragFrom === -1 && (Math.abs(mouse.x - px) > 4 || Math.abs(mouse.y - py) > 4)) {
                                                fCard.dragX = fCard.homeX
                                                fCard.dragY = fCard.homeY
                                                root.folderDragFrom = fCard.realIdx
                                                root.folderDragHover = fCard.realIdx
                                            }
                                            if (!fCard.isDragging) return
                                            const p = fCard.mapToItem(folderGridArea, mouse.x, mouse.y)
                                            fCard.dragX = Math.max(0, Math.min(folderGridArea.width - fCard.width, p.x - px))
                                            fCard.dragY = Math.max(0, Math.min(folderGridArea.height - fCard.height, p.y - py))
                                            const col = Math.max(0, Math.min(folderGridArea.cols - 1, Math.floor(p.x / folderGridArea.cellW)))
                                            const row = Math.max(0, Math.floor(p.y / folderGridArea.cellH))
                                            const idx = Math.max(0, Math.min(folderGridArea.itemsList.length - 1, row * folderGridArea.cols + col))
                                            if (idx !== root.folderDragHover) root.folderDragHover = idx
                                        }
    
                                        onReleased: mouse => {
                                            if (fCard.isDragging) {
                                                const f = root.folderDragFrom
                                                const t = root.folderDragHover
                                                root.folderDragFrom = -1
                                                root.folderDragHover = -1
                                                if (f !== t) root.moveInFolder(root.openFolderIndex, f, t)
                                            } else if (mouse.button === Qt.RightButton) {
                                                root.removeFromFolder(root.openFolderIndex, modelData.id)
                                            } else if (mouse.button === Qt.LeftButton) {
                                                root.openFolderIndex = -1
                                                root.launchApp(modelData)
                                            }
                                        }
    
                                        onCanceled: {
                                            root.folderDragFrom = -1
                                            root.folderDragHover = -1
                                        }
                                    }
                                }
                            }
                        }
                    }
    }
    }
    }
    }
}
