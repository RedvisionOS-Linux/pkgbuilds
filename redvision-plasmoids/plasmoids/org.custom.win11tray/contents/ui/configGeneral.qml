import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.plasma.plasma5support as Plasma5Support
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM

KCM.SimpleKCM {
    property string cfg_pinnedIds
    property var allItems: []
    property var pinnedList: cfg_pinnedIds ? cfg_pinnedIds.split(",").filter(s => s.length > 0) : []

    Plasma5Support.DataSource {
        id: reader
        engine: "executable"
        connectedSources: []
        onNewData: (sourceName, data) => {
            disconnectSource(sourceName)
            if (data.stdout) {
                try {
                    allItems = JSON.parse(data.stdout)
                } catch (e) {}
            }
        }
        Component.onCompleted: connectSource("cat \"${XDG_RUNTIME_DIR:-/tmp}/win11_tray_$(id -u).json\" 2>/dev/null || echo '[]'")
    }

    function togglePin(itemId, checked) {
        let list = pinnedList.slice()
        const idx = list.indexOf(itemId)
        if (checked && idx === -1) list.push(itemId)
        else if (!checked && idx !== -1) list.splice(idx, 1)
        pinnedList = list
        cfg_pinnedIds = list.join(",")
    }

    Kirigami.FormLayout {
        QQC2.Label {
            Kirigami.FormData.label: "Отображение:"
            text: "Отметьте приложения, которые должны быть видны прямо на панели задач:"
            wrapMode: Text.WordWrap
        }

        Repeater {
            model: allItems
            delegate: QQC2.CheckBox {
                text: (modelData.title || modelData.id) + " (" + modelData.id + ")"
                checked: pinnedList.indexOf(modelData.id) !== -1
                onToggled: togglePin(modelData.id, checked)
            }
        }

        QQC2.Label {
            visible: allItems.length === 0
            text: "Сейчас нет активных фоновых приложений"
            opacity: 0.6
        }
    }
}
