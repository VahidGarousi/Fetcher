import QtQuick
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui

BarWidget {
  id: root
  moduleName: "vahid.downloader"
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  property bool popupOpen: false
  property bool daemonOnline: false
  property int activeJobs: 0
  property int totalJobs: 0
  property string statusMessage: ""

  function close() { popupOpen = false }

  function refreshStatus() {
    if (!queryProc.running) {
      queryProc.running = true
    }
  }

  Translations {
    id: strings
    directory: Qt.resolvedUrl("i18n")
  }

  Process {
    id: queryProc
    command: [
      "python3",
      "-c",
      "import json,os,socket; p=os.path.join(os.environ.get('XDG_RUNTIME_DIR','/tmp'),'ytdl.sock'); s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM); s.settimeout(1.0); s.connect(p); s.sendall(b'{\"id\":1,\"method\":\"list_jobs\",\"params\":{}}\\n'); d=s.recv(65536).decode('utf-8','replace').splitlines()[0]; s.close(); j=json.loads(d).get('result',[]); a=sum(1 for x in j if x.get('status') in ('queued','resolving','downloading','waiting_network','merging','verifying')); print(json.dumps({'online':True,'active':a,'total':len(j)}))"
    ]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try {
          var parsed = JSON.parse(String(text || "").trim())
          root.daemonOnline = !!parsed.online
          root.activeJobs = Number(parsed.active || 0)
          root.totalJobs = Number(parsed.total || 0)
          root.statusMessage = ""
        } catch (err) {
          root.daemonOnline = false
          root.activeJobs = 0
          root.totalJobs = 0
        }
      }
    }
    onExited: function(exitCode) {
      if (exitCode !== 0) {
        root.daemonOnline = false
        root.activeJobs = 0
        root.totalJobs = 0
      }
    }
  }

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: root.activeJobs > 0 ? ("󰇚 " + Commons.I18n.formatNumber(root.activeJobs)) : "󰇚"
    active: root.activeJobs > 0
    tooltipText: root.daemonOnline ? strings.t("tooltip_online") : strings.t("tooltip_offline")
    onPressed: function(mouseButton) {
      if (mouseButton === Qt.RightButton) {
        root.bar.run("ytdl")
      } else {
        root.popupOpen = !root.popupOpen
        if (root.popupOpen) root.refreshStatus()
      }
    }
  }

  PopupCard {
    id: popup
    anchorItem: root
    bar: root.bar
    owner: root
    open: root.popupOpen
    contentWidth: popup.fittedContentWidth(Style.space(260))
    contentHeight: popup.fittedContentHeight(column.implicitHeight)

    Column {
      id: column
      width: parent.width
      spacing: Style.space(8)

      Text {
        textFormat: Text.PlainText
        text: strings.t("title")
        color: Commons.Color.popups.text
        font.family: Style.font.family
        font.pixelSize: Style.font.subtitle
        font.bold: true
      }

      Text {
        textFormat: Text.PlainText
        text: root.daemonOnline
          ? (strings.t("active_prefix") + ": " + Commons.I18n.formatNumber(root.activeJobs) + " / " + Commons.I18n.formatNumber(root.totalJobs))
          : strings.t("daemon_offline")
        color: Commons.Color.popups.text
        font.family: Style.font.family
        font.pixelSize: Style.font.body
        wrapMode: Text.WordWrap
        width: parent.width
      }

      Row {
        spacing: Style.space(8)

        Rectangle {
          width: Style.space(116)
          height: Style.space(30)
          radius: Style.radius ? Style.radius : 4
          color: Commons.Color.accent

          Text {
            anchors.centerIn: parent
            textFormat: Text.PlainText
            text: strings.t("open_app")
            color: Commons.Color.background
            font.family: Style.font.family
            font.pixelSize: Style.font.body
          }

          MouseArea {
            anchors.fill: parent
            onClicked: {
              root.close()
              root.bar.run("ytdl")
            }
          }
        }

        Rectangle {
          width: Style.space(116)
          height: Style.space(30)
          radius: Style.radius ? Style.radius : 4
          color: "transparent"
          border.width: 1
          border.color: Commons.Color.popups.text

          Text {
            anchors.centerIn: parent
            textFormat: Text.PlainText
            text: strings.t("start_daemon")
            color: Commons.Color.popups.text
            font.family: Style.font.family
            font.pixelSize: Style.font.body
          }

          MouseArea {
            anchors.fill: parent
            onClicked: {
              root.bar.run("ytdl daemon")
              root.refreshStatus()
            }
          }
        }
      }
    }
  }
}
