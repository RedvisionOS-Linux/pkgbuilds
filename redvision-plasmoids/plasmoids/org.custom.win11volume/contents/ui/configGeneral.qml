import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM

KCM.SimpleKCM {
    property alias cfg_showPlayer: playerCheck.checked
    property alias cfg_showVisualizer: vizCheck.checked
    property alias cfg_showMic: micCheck.checked
    property alias cfg_showHud: hudCheck.checked
    property alias cfg_wheelStep: stepSpin.value

    Kirigami.FormLayout {
        QQC2.CheckBox {
            id: playerCheck
            Kirigami.FormData.label: "Элементы окна:"
            text: "Показывать мини-плеер (MPRIS)"
        }

        QQC2.CheckBox {
            id: vizCheck
            text: "Живой визуализатор (cava) внутри карточки плеера"
            enabled: playerCheck.checked
        }

        QQC2.CheckBox {
            id: micCheck
            text: "Показывать регулятор громкости микрофона"
        }

        QQC2.CheckBox {
            id: hudCheck
            Kirigami.FormData.label: "Управление:"
            text: "Показывать HUD-оверлей при прокрутке колесом мыши"
        }

        QQC2.SpinBox {
            id: stepSpin
            Kirigami.FormData.label: "Шаг колеса мыши (%):"
            from: 1
            to: 20
            stepSize: 1
        }
    }
}
