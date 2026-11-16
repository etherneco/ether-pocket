#pragma once

#include <QObject>
#include <QProcess>

// One utterance at a time. Process startup and stdin delivery use the event loop.
class ReadAloud final : public QObject {
    Q_OBJECT
public:
    explicit ReadAloud(QObject *parent = nullptr);
    ~ReadAloud() override;
    bool busy() const { return m_active; }
    void start(const QString &text, const QString &voice, int rate, const QString &output);
    void stop();

signals:
    void busyChanged();
    void failed(const QString &message);

private:
    void finish();
    void fail(const QString &message);
    QProcess *m_synthesis, *m_playback;
    QByteArray m_text, m_audio;
    QString m_output;
    bool m_active = false;
    bool m_stopped = false;
    bool m_failed = false;
};
