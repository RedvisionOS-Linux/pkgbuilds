import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.extras as PlasmaExtras
import org.kde.plasma.plasma5support as Plasma5Support
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root

    preferredRepresentation: compactRepresentation

    property var trayItems: []
    property int dragFromIndex: -1
    property int dragHoverIndex: -1
    property string draggingHiddenId: ""
    property bool willUnpin: false

    property var activeMenuItems: []
    property var activeMenuTarget: null

    readonly property string bridgeScriptPath: decodeURIComponent(Qt.resolvedUrl("../scripts/win11-tray-bridge.py").toString().replace("file://", ""))

    readonly property var pinnedIds: {
        const raw = Plasmoid.configuration.pinnedIds || ""
        return raw.length > 0 ? raw.split(",").filter(s => s.length > 0) : []
    }

    readonly property var pinnedItems: {
        let res = []
        for (let j = 0; j < pinnedIds.length; j++) {
            const targetId = pinnedIds[j]
            for (let i = 0; i < trayItems.length; i++) {
                if (trayItems[i].id === targetId) {
                    res.push(trayItems[i])
                    break
                }
            }
        }
        return res
    }

    readonly property var hiddenItems: {
        let res = []
        for (let i = 0; i < trayItems.length; i++) {
            if (pinnedIds.indexOf(trayItems[i].id) === -1) res.push(trayItems[i])
        }
        return res
    }

    function shellQuote(str) {
        return "'" + String(str || "").replace(/'/g, "'\\''") + "'"
    }

    function savePinnedOrder(newList) {
        Plasmoid.configuration.pinnedIds = newList.join(",")
    }

    function pinItem(itemId, insertIndex) {
        let list = pinnedIds.slice()
        const oldIdx = list.indexOf(itemId)
        if (oldIdx !== -1) list.splice(oldIdx, 1)
        if (insertIndex === undefined || insertIndex < 0 || insertIndex > list.length) {
            list.push(itemId)
        } else {
            list.splice(insertIndex, 0, itemId)
        }
        savePinnedOrder(list)
    }

    function unpinItem(itemId) {
        let list = pinnedIds.slice()
        const idx = list.indexOf(itemId)
        if (idx !== -1) {
            list.splice(idx, 1)
            savePinnedOrder(list)
        }
    }

    function movePinned(fromIndex, toIndex) {
        if (fromIndex === toIndex || fromIndex < 0 || toIndex < 0) return
        let list = pinnedIds.slice()
        if (fromIndex >= list.length || toIndex >= list.length) return
        const movedItem = list.splice(fromIndex, 1)[0]
        list.splice(toIndex, 0, movedItem)
        savePinnedOrder(list)
    }

    function triggerClick(itemData, btn, gx, gy) {
        if (!itemData) return
        const cmd = "python3 '" + root.bridgeScriptPath + "' --click " +
                    shellQuote(itemData.service) + " " +
                    shellQuote(itemData.path) + " " +
                    shellQuote(btn) + " " + Math.round(gx) + " " + Math.round(gy)
        actionRunner.exec(cmd)
    }

    function openContextMenuFor(itemData, gx, gy) {
        if (!itemData) return
        root.activeMenuTarget = itemData
        root.activeMenuItems = []
        if (itemData.menu && itemData.menu !== "" && itemData.menu !== "/") {
            const cmd = "python3 '" + root.bridgeScriptPath + "' --get-menu " +
                        shellQuote(itemData.service) + " " +
                        shellQuote(itemData.menu)
            menuFetcher.exec(cmd)
        } else {
            triggerClick(itemData, "right", gx, gy)
        }
    }

    // 1. Отдельный поток для чтения состояния каждые 400 мс (реалтайм текст и иконки)
    Plasma5Support.DataSource {
        id: stateReader
        engine: "executable"
        connectedSources: []
        onNewData: (sourceName, data) => {
            disconnectSource(sourceName)
            if (data.stdout) {
                try {
                    const parsed = JSON.parse(data.stdout)
                    if (JSON.stringify(parsed) !== JSON.stringify(root.trayItems)) {
                        root.trayItems = parsed
                    }
                } catch (e) {}
            }
        }
        function refresh() {
            connectSource("cat \"${XDG_RUNTIME_DIR:-/tmp}/win11_tray_$(id -u).json\" 2>/dev/null || echo '[]'")
        }
    }

    // The tray bridge must be running as a StatusNotifierHost; the bridge locks
    // itself so repeated starts after plasmoid reloads are harmless
    Plasma5Support.DataSource {
        id: bridgeStarter
        engine: "executable"
        connectedSources: []
        onNewData: (sourceName, data) => disconnectSource(sourceName)
        function ensureRunning() {
            connectSource("nohup python3 '" + root.bridgeScriptPath + "' --daemon </dev/null >/dev/null 2>&1 &")
        }
    }

    Component.onCompleted: bridgeStarter.ensureRunning()

    // 2. Отдельный поток для загрузки пунктов dbusmenu по правому клику
    Plasma5Support.DataSource {
        id: menuFetcher
        engine: "executable"
        connectedSources: []
        onNewData: (sourceName, data) => {
            disconnectSource(sourceName)
            if (data.stdout) {
                try {
                    const items = JSON.parse(data.stdout)
                    if (items && items.length > 0) {
                        root.activeMenuItems = items
                        root.expanded = true
                    } else if (root.activeMenuTarget) {
                        triggerClick(root.activeMenuTarget, "right", 0, 0)
                    }
                } catch (e) {}
            }
        }
        function exec(cmd) {
            connectSource(cmd)
        }
    }

    // 3. Отдельный поток для мгновенного выполнения кликов и пунктов меню
    Plasma5Support.DataSource {
        id: actionRunner
        engine: "executable"
        connectedSources: []
        onNewData: (sourceName, data) => {
            disconnectSource(sourceName)
            stateReader.refresh()
        }
        function exec(cmd) {
            connectSource(cmd)
        }
    }

    Timer {
        interval: 400
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: stateReader.refresh()
    }

    onExpandedChanged: {
        if (!expanded) {
            activeMenuItems = []
        }
    }

    // Компактное представление на панели задач
    compactRepresentation: Item {
        id: panelContainer

        readonly property int slotStep: 30
        readonly property int arrowWidth: 26
        readonly property int extraSlot: (root.draggingHiddenId !== "") ? slotStep : 0
        readonly property int pinnedAreaWidth: root.pinnedItems.length * slotStep + extraSlot

        implicitWidth: pinnedAreaWidth + arrowWidth
        Layout.minimumWidth: implicitWidth
        Layout.preferredWidth: implicitWidth
        Layout.fillHeight: true

        Behavior on implicitWidth {
            NumberAnimation { duration: 160; easing.type: Easing.OutCubic }
        }

        DropArea {
            id: panelDropArea
            x: -60
            y: -16
            width: parent.width + 80
            height: parent.height + 32

            onDropped: drop => {
                if (root.draggingHiddenId !== "") {
                    root.pinItem(root.draggingHiddenId)
                    root.draggingHiddenId = ""
                    root.expanded = false
                }
            }
        }

        Rectangle {
            visible: root.draggingHiddenId !== ""
            x: root.pinnedItems.length * panelContainer.slotStep
            y: 4
            width: 28
            height: panelContainer.height - 8
            radius: 5
            color: Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.22)
            border.width: 1
            border.color: Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.8)
        }

        // Закреплённые значки на панели
        Repeater {
            id: pinnedRepeater
            model: root.pinnedItems

            delegate: Item {
                id: pinnedSlot
                width: 28
                height: panelContainer.height

                readonly property int realIndex: index
                readonly property bool isDragging: root.dragFromIndex === realIndex

                readonly property int visualIndex: {
                    if (root.dragFromIndex === -1 || root.dragHoverIndex === -1 || isDragging) {
                        return realIndex
                    }
                    if (root.dragFromIndex < root.dragHoverIndex) {
                        if (realIndex > root.dragFromIndex && realIndex <= root.dragHoverIndex) return realIndex - 1
                    } else if (root.dragFromIndex > root.dragHoverIndex) {
                        if (realIndex >= root.dragHoverIndex && realIndex < root.dragFromIndex) return realIndex + 1
                    }
                    return realIndex
                }

                x: visualIndex * panelContainer.slotStep
                y: 0

                Behavior on x {
                    NumberAnimation { duration: 180; easing.type: Easing.OutCubic }
                }

                Item {
                    id: pinnedDragProxy
                    width: 20
                    height: 20
                    property string dragItemId: modelData.id

                    Drag.active: pinnedDelegate.dragActive
                    Drag.dragType: Drag.Automatic
                    Drag.supportedActions: Qt.MoveAction
                    Drag.hotSpot.x: 10
                    Drag.hotSpot.y: 10

                    Drag.onDragFinished: dropAction => {
                        const from = root.dragFromIndex
                        const to = root.dragHoverIndex
                        const unpin = root.willUnpin || (dropAction === Qt.IgnoreAction)
                        root.dragFromIndex = -1
                        root.dragHoverIndex = -1
                        root.willUnpin = false

                        if (unpin) {
                            root.unpinItem(modelData.id)
                        } else if (from !== -1 && to !== -1 && from !== to) {
                            root.movePinned(from, to)
                        }
                    }
                }

                // Нативный перехват правого клика до системного меню плазмоида
                TapHandler {
                    acceptedButtons: Qt.RightButton
                    gesturePolicy: TapHandler.ReleaseWithinBounds
                    onTapped: eventPoint => {
                        const gPos = pinnedSlot.mapToGlobal(eventPoint.position.x, eventPoint.position.y)
                        root.openContextMenuFor(modelData, gPos.x, gPos.y)
                    }
                }

                MouseArea {
                    id: pinnedDelegate
                    anchors.fill: parent
                    hoverEnabled: true
                    acceptedButtons: Qt.LeftButton | Qt.MiddleButton
                    cursorShape: dragActive ? Qt.ClosedHandCursor : Qt.PointingHandCursor

                    property real pressX: 0
                    property real pressY: 0
                    property bool dragActive: false

                    PlasmaComponents.ToolTip {
                        visible: pinnedDelegate.containsMouse && !dragActive
                        text: modelData.title || ""
                    }

                    Rectangle {
                        anchors.fill: parent
                        anchors.topMargin: 4
                        anchors.bottomMargin: 4
                        radius: 5
                        color: pinnedSlot.isDragging
                               ? Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.2)
                               : (pinnedDelegate.containsMouse
                                  ? Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.08)
                                  : "transparent")
                        border.width: (pinnedSlot.isDragging || pinnedDelegate.containsMouse) ? 1 : 0
                        border.color: pinnedSlot.isDragging
                                      ? Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.7)
                                      : Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.16)
                    }

                    Kirigami.Icon {
                        id: pinnedIconObj
                        anchors.centerIn: parent
                        width: 18
                        height: 18
                        isMask: false
                        opacity: pinnedSlot.isDragging ? 0.35 : 1.0
                        source: modelData.icon || "application-x-executable"

                        Behavior on opacity {
                            NumberAnimation { duration: 120 }
                        }
                    }

                    onPressed: mouse => {
                        pressX = mouse.x
                        pressY = mouse.y
                        dragActive = false
                    }

                    onPositionChanged: mouse => {
                        if (!(pressedButtons & Qt.LeftButton)) return
                        if (!dragActive && (Math.abs(mouse.x - pressX) > 5 || Math.abs(mouse.y - pressY) > 5)) {
                            root.dragFromIndex = pinnedSlot.realIndex
                            root.dragHoverIndex = pinnedSlot.realIndex
                            pinnedIconObj.grabToImage(result => {
                                pinnedDragProxy.Drag.imageSource = result.url
                                pinnedDelegate.dragActive = true
                            }, Qt.size(20, 20))
                        }
                        if (!dragActive) return

                        const posInPanel = pinnedSlot.mapToItem(panelContainer, mouse.x, mouse.y)
                        if (posInPanel.x >= root.pinnedItems.length * panelContainer.slotStep - 4 || posInPanel.y < -14) {
                            root.willUnpin = true
                        } else {
                            root.willUnpin = false
                            const targetIdx = Math.max(0, Math.min(root.pinnedItems.length - 1, Math.floor(posInPanel.x / panelContainer.slotStep)))
                            if (targetIdx !== root.dragHoverIndex) {
                                root.dragHoverIndex = targetIdx
                            }
                        }
                    }

                    onReleased: mouse => {
                        if (!dragActive) {
                            const gPos = pinnedSlot.mapToGlobal(mouse.x, mouse.y)
                            if (mouse.button === Qt.MiddleButton) {
                                root.triggerClick(modelData, "middle", gPos.x, gPos.y)
                            } else if (mouse.button === Qt.LeftButton) {
                                root.triggerClick(modelData, "left", gPos.x, gPos.y)
                            }
                        }
                        dragActive = false
                    }

                    onCanceled: {
                        dragActive = false
                        root.dragFromIndex = -1
                        root.dragHoverIndex = -1
                        root.willUnpin = false
                    }
                }
            }
        }

        // Кнопка-стрелочка справа
        MouseArea {
            id: arrowArea
            x: panelContainer.pinnedAreaWidth
            y: 0
            width: panelContainer.arrowWidth
            height: panelContainer.height
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: {
                root.activeMenuItems = []
                root.expanded = !root.expanded
            }

            Behavior on x {
                NumberAnimation { duration: 160; easing.type: Easing.OutCubic }
            }

            DropArea {
                anchors.fill: parent
                onEntered: {
                    if (root.dragFromIndex !== -1) root.willUnpin = true
                }
                onDropped: {
                    if (root.dragFromIndex !== -1) root.willUnpin = true
                }
            }

            PlasmaComponents.ToolTip {
                visible: arrowArea.containsMouse && root.dragFromIndex === -1
                text: "Скрытые значки"
            }

            Rectangle {
                anchors.fill: parent
                anchors.topMargin: 4
                anchors.bottomMargin: 4
                radius: 5
                color: root.willUnpin
                       ? Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.3)
                       : ((arrowArea.containsMouse || root.expanded)
                          ? Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.08)
                          : "transparent")
                border.width: (arrowArea.containsMouse || root.expanded || root.willUnpin) ? 1 : 0
                border.color: root.willUnpin
                              ? Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.85)
                              : Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.14)

                Behavior on color {
                    ColorAnimation { duration: 120 }
                }
            }

            Kirigami.Icon {
                anchors.centerIn: parent
                width: 14
                height: 14
                source: "arrow-up"
                rotation: root.expanded ? 180 : 0
                color: Kirigami.Theme.textColor

                Behavior on rotation {
                    NumberAnimation { duration: 160; easing.type: Easing.OutCubic }
                }
            }
        }
    }

    // Всплывающее окно: сетка скрытых значков + панель контекстного меню по правому клику
    fullRepresentation: PlasmaExtras.Representation {
        id: popupRoot
        readonly property int columnsCount: 3
        readonly property int cellSize: 44
        readonly property int rowsCount: Math.max(1, Math.ceil(root.hiddenItems.length / columnsCount))

        readonly property bool showingMenu: root.activeMenuItems.length > 0

        Layout.minimumWidth: showingMenu ? 230 : (columnsCount * cellSize + 16)
        Layout.preferredWidth: Layout.minimumWidth
        Layout.minimumHeight: showingMenu ? (menuCol.implicitHeight + 16) : (rowsCount * cellSize + 16)
        Layout.preferredHeight: Layout.minimumHeight

        // Режим 1: Нативное контекстное меню приложения (при правом клике по иконке)
        ColumnLayout {
            id: menuCol
            visible: popupRoot.showingMenu
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 8
            spacing: 2

            RowLayout {
                Layout.fillWidth: true
                spacing: 6

                PlasmaComponents.ToolButton {
                    icon.name: "arrow-left"
                    visible: root.hiddenItems.length > 0
                    onClicked: root.activeMenuItems = []
                }

                PlasmaComponents.Label {
                    Layout.fillWidth: true
                    text: root.activeMenuTarget ? (root.activeMenuTarget.title || root.activeMenuTarget.id) : ""
                    font.pixelSize: 11
                    font.bold: true
                    opacity: 0.75
                    elide: Text.ElideRight
                }
            }

            Repeater {
                model: root.activeMenuItems

                delegate: Item {
                    Layout.fillWidth: true
                    height: modelData.separator ? 7 : 30

                    Rectangle {
                        visible: modelData.separator
                        anchors.centerIn: parent
                        width: parent.width - 8
                        height: 1
                        color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.14)
                    }

                    MouseArea {
                        id: menuBtnArea
                        visible: !modelData.separator
                        anchors.fill: parent
                        hoverEnabled: true
                        enabled: modelData.enabled !== false
                        cursorShape: Qt.PointingHandCursor

                        Rectangle {
                            anchors.fill: parent
                            radius: 5
                            color: menuBtnArea.containsMouse
                                   ? Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.25)
                                   : "transparent"
                        }

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 8
                            anchors.rightMargin: 8
                            spacing: 8

                            Kirigami.Icon {
                                width: 16
                                height: 16
                                visible: (modelData.icon || "") !== ""
                                source: modelData.icon || ""
                            }

                            PlasmaComponents.Label {
                                Layout.fillWidth: true
                                text: modelData.label || ""
                                font.pixelSize: 12
                                opacity: (modelData.enabled === false) ? 0.45 : 1.0
                                elide: Text.ElideRight
                            }
                        }

                        onClicked: {
                            if (root.activeMenuTarget) {
                                const cmd = "python3 '" + root.bridgeScriptPath + "' --menu-event " +
                                            root.shellQuote(root.activeMenuTarget.service) + " " +
                                            root.shellQuote(root.activeMenuTarget.menu) + " " +
                                            modelData.id
                                actionRunner.exec(cmd)
                            }
                            root.activeMenuItems = []
                            root.expanded = false
                        }
                    }
                }
            }
        }

        // Режим 2: Сетка скрытых значков
        Item {
            id: gridContainer
            visible: !popupRoot.showingMenu
            anchors.fill: parent
            anchors.margins: 8

            DropArea {
                anchors.fill: parent
                onDropped: {
                    if (root.dragFromIndex !== -1) root.willUnpin = true
                }
            }

            PlasmaComponents.Label {
                anchors.centerIn: parent
                visible: root.hiddenItems.length === 0
                text: "Нет скрытых значков"
                opacity: 0.6
                font.pixelSize: 12
            }

            Repeater {
                model: root.hiddenItems

                delegate: Item {
                    id: gridSlot
                    width: 40
                    height: 40

                    readonly property int col: index % 3
                    readonly property int row: Math.floor(index / 3)
                    x: col * 44 + 2
                    y: row * 44 + 2

                    Behavior on x {
                        NumberAnimation { duration: 180; easing.type: Easing.OutCubic }
                    }
                    Behavior on y {
                        NumberAnimation { duration: 180; easing.type: Easing.OutCubic }
                    }

                    Item {
                        id: hiddenDragProxy
                        width: 20
                        height: 20
                        property string dragItemId: modelData.id

                        Drag.active: itemDelegate.dragActive
                        Drag.dragType: Drag.Automatic
                        Drag.supportedActions: Qt.MoveAction
                        Drag.hotSpot.x: 10
                        Drag.hotSpot.y: 10

                        Drag.onDragFinished: dropAction => {
                            itemDelegate.dragActive = false
                            root.draggingHiddenId = ""
                        }
                    }

                    TapHandler {
                        acceptedButtons: Qt.RightButton
                        gesturePolicy: TapHandler.ReleaseWithinBounds
                        onTapped: eventPoint => {
                            const gPos = gridSlot.mapToGlobal(eventPoint.position.x, eventPoint.position.y)
                            root.openContextMenuFor(modelData, gPos.x, gPos.y)
                        }
                    }

                    MouseArea {
                        id: itemDelegate
                        anchors.fill: parent
                        hoverEnabled: true
                        acceptedButtons: Qt.LeftButton | Qt.MiddleButton
                        cursorShape: dragActive ? Qt.ClosedHandCursor : Qt.PointingHandCursor

                        property real pressX: 0
                        property real pressY: 0
                        property bool dragActive: false

                        PlasmaComponents.ToolTip {
                            visible: itemDelegate.containsMouse && !dragActive
                            text: (modelData.title || "") + "\n(Потяните на панель, чтобы закрепить)"
                        }

                        Rectangle {
                            anchors.fill: parent
                            radius: 6
                            color: (itemDelegate.containsMouse)
                                   ? Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.14)
                                   : "transparent"
                            border.width: (itemDelegate.containsMouse) ? 1 : 0
                            border.color: Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.45)

                            Behavior on color {
                                ColorAnimation { duration: 100 }
                            }
                        }

                        Kirigami.Icon {
                            id: hiddenIconObj
                            anchors.centerIn: parent
                            width: 20
                            height: 20
                            isMask: false
                            opacity: 1.0
                            source: modelData.icon || "application-x-executable"

                            Behavior on opacity {
                                NumberAnimation { duration: 120 }
                            }
                        }

                        onPressed: mouse => {
                            pressX = mouse.x
                            pressY = mouse.y
                            dragActive = false
                        }

                        onPositionChanged: mouse => {
                            if (!(pressedButtons & Qt.LeftButton)) return
                            if (!dragActive && (Math.abs(mouse.x - pressX) > 5 || Math.abs(mouse.y - pressY) > 5)) {
                                root.draggingHiddenId = modelData.id
                                hiddenIconObj.grabToImage(result => {
                                    hiddenDragProxy.Drag.imageSource = result.url
                                    itemDelegate.dragActive = true
                                }, Qt.size(20, 20))
                            }
                        }

                        onReleased: mouse => {
                            if (!dragActive) {
                                const gPos = gridSlot.mapToGlobal(mouse.x, mouse.y)
                                if (mouse.button === Qt.MiddleButton) {
                                    root.triggerClick(modelData, "middle", gPos.x, gPos.y)
                                } else if (mouse.button === Qt.LeftButton) {
                                    root.triggerClick(modelData, "left", gPos.x, gPos.y)
                                }
                                root.expanded = false
                            }
                            dragActive = false
                        }

                        onCanceled: {
                            dragActive = false
                            root.draggingHiddenId = ""
                        }
                    }
                }
            }
        }
    }
}
