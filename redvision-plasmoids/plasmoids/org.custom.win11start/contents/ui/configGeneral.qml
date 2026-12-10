import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM

KCM.SimpleKCM {
    property string cfg_buttonIcon
    property int cfg_layoutPreset
    property string cfg_pinnedIds

    Kirigami.FormLayout {
        QQC2.ComboBox {
            Kirigami.FormData.label: "Пресет макета (ArcMenu):"
            model: [
                "0 — Windows 11 (Сетка + Все приложения)",
                "1 — Windows 10 (Список + Красные плитки)",
                "2 — Компактный (Категории + Список)",
                "3 — Минималистичный (Лаунчер)"
            ]
            currentIndex: cfg_layoutPreset
            onActivated: idx => { cfg_layoutPreset = idx }
        }

        QQC2.TextField {
            Kirigami.FormData.label: "Иконка кнопки «Пуск»:"
            text: cfg_buttonIcon
            onTextEdited: cfg_buttonIcon = text
            Layout.fillWidth: true
        }
    }
}
