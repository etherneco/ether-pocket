#include "readaloud.h"
#include <QCoreApplication>

ReadAloud::ReadAloud(QObject *parent)
    : QObject(parent), m_synthesis(new QProcess(this)), m_playback(new QProcess(this))
{
    connect(m_synthesis, &QProcess::started, this, [this] {
        if (m_stopped) {
            m_synthesis->kill();
            return;
        }
        m_synthesis->write(m_text);
        m_synthesis->closeWriteChannel();
        m_text.clear();
    });
    connect(m_synthesis, &QProcess::readyReadStandardOutput, this, [this] {
        const auto data = m_synthesis->readAllStandardOutput();
        if (m_stopped) return;
        if (m_audio.size() + data.size() > 16000000) {
            fail("Speech synthesis output is too large");
            return;
        }
        m_audio += data;
    });
    connect(m_synthesis, &QProcess::readyReadStandardError, this, [this] {
        m_synthesis->readAllStandardError();
    });
    connect(m_synthesis, &QProcess::finished, this,
            [this](int code, QProcess::ExitStatus status) {
        if (m_stopped) {
            finish();
            return;
        }
        if (code != 0 || status != QProcess::NormalExit || m_audio.isEmpty()) {
            fail("Speech synthesis failed");
            return;
        }
        QStringList args{"--file-format=wav"};
        if (!m_output.isEmpty()) args << "--device=" + m_output;
        m_playback->start("paplay", args);
    });
    connect(m_playback, &QProcess::started, this, [this] {
        if (m_stopped) {
            m_playback->kill();
            return;
        }
        m_playback->write(m_audio);
        m_playback->closeWriteChannel();
        m_audio.clear();
    });
    // Discard helper output continuously so a noisy helper cannot fill memory.
    connect(m_playback, &QProcess::readyReadStandardOutput, this, [this] {
        m_playback->readAllStandardOutput();
    });
    connect(m_playback, &QProcess::readyReadStandardError, this, [this] {
        m_playback->readAllStandardError();
    });
    connect(m_playback, &QProcess::finished, this,
            [this](int code, QProcess::ExitStatus status) {
        if (!m_stopped && (code != 0 || status != QProcess::NormalExit))
            fail("Audio playback failed; check the output device");
        else
            finish();
    });
    connect(m_synthesis, &QProcess::errorOccurred, this, [this](QProcess::ProcessError error) {
        if (m_stopped) {
            if (error == QProcess::FailedToStart) finish();
            return;
        }
        fail(error == QProcess::FailedToStart
                 ? "Install eSpeak NG to read messages aloud" : "Speech synthesis failed");
    });
    connect(m_playback, &QProcess::errorOccurred, this, [this](QProcess::ProcessError error) {
        if (m_stopped) {
            if (error == QProcess::FailedToStart) finish();
            return;
        }
        fail("Audio playback failed; check the output device");
    });
}

ReadAloud::~ReadAloud()
{
    // Detach running helpers until their exit is delivered; destroying a
    // QProcess here would synchronously wait for it on the GUI thread.
    for (auto *process : {m_synthesis, m_playback}) {
        process->disconnect(this);
        if (process->state() == QProcess::NotRunning) {
            delete process;
            continue;
        }
        process->setParent(QCoreApplication::instance());
        connect(process, &QProcess::stateChanged, process, [process](QProcess::ProcessState state) {
            if (state == QProcess::NotRunning) process->deleteLater();
        });
        connect(process, &QProcess::started, process, &QProcess::kill);
        process->kill();
    }
}

void ReadAloud::start(const QString &text, const QString &voice, int rate, const QString &output)
{
    if (m_active || text.isEmpty()) return;
    m_stopped = m_failed = false;
    m_audio.clear();
    m_text = text.left(6000).toUtf8();
    m_output = output;
    m_active = true;
    m_synthesis->start("espeak-ng", {"--stdout", "-v", voice, "-s", QString::number(rate), "--stdin"});
    emit busyChanged();
}

void ReadAloud::stop()
{
    if (!m_active) return;
    m_stopped = true;
    m_text.clear();
    m_audio.clear();
    m_synthesis->kill();
    m_playback->kill();
    finish();
}

void ReadAloud::fail(const QString &message)
{
    const bool notify = !m_failed;
    m_failed = true;
    stop();
    if (notify) emit failed(message);
}

void ReadAloud::finish()
{
    if (!m_active || m_synthesis->state() != QProcess::NotRunning
        || m_playback->state() != QProcess::NotRunning)
        return;
    m_text.clear();
    m_audio.clear();
    m_active = false;
    emit busyChanged();
}
