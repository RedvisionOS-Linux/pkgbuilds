import QtQuick
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM

KCM.SimpleKCM {
    property alias cfg_showSeconds: showSecondsCheckBox.checked
    property string cfg_dateFormat
    property alias cfg_timeFontSize: timeSizeSpinBox.value
    property alias cfg_dateFontSize: dateSizeSpinBox.value

    readonly property var dateFormats: [
        { label: "26.11.2026 (dd.MM.yyyy)", value: "dd.MM.yyyy" },
        { label: "26.11.26 (dd.MM.yy)", value: "dd.MM.yy" },
        { label: "26 ноя 2026 (d MMM yyyy)", value: "d MMM yyyy" },
        { label: "чт, 26.11 (ddd, dd.MM)", value: "ddd, dd.MM" },
        { label: "2026-11-26 (yyyy-MM-dd)", value: "yyyy-MM-dd" }
    ]

    Component.onCompleted: {
        for (let i = 0; i < dateFormats.length; i++) {
            if (dateFormats[i].value === cfg_dateFormat) {
                dateFormatCombo.currentIndex = i
                break
            }
        }
    }

    Kirigami.FormLayout {
        QQC2.CheckBox {
            id: showSecondsCheckBox
            Kirigami.FormData.label: "Время:"
            text: "Показывать секунды"
        }

        QQC2.ComboBox {
            id: dateFormatCombo
            Kirigami.FormData.label: "Формат даты:"
            model: dateFormats
            textRole: "label"
            onActivated: index => {
                cfg_dateFormat = dateFormats[index].value
            }
        }

        QQC2.SpinBox {
            id: timeSizeSpinBox
            Kirigami.FormData.label: "Шрифт времени (px):"
            from: 8
            to: 24
        }

        QQC2.SpinBox {
            id: dateSizeSpinBox
            Kirigami.FormData.label: "Шрифт даты (px):"
            from: 8
            to: 24
        }
    }
}
