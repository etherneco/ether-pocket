#include "readaloud.h"
#include <QFile>
#include <QSignalSpy>
#include <QPointer>
#include <QTemporaryDir>
#include <QTimer>
#include <QtTest>

class ReadAloudTest : public QObject {
    Q_OBJECT
    QTemporaryDir m_directory;
    QByteArray m_oldPath;
    QString m_output;

    bool helper(const QString &name, const QByteArray &script)
    {
        QFile file(m_directory.path() + "/" + name);
        return file.open(QIODevice::WriteOnly | QIODevice::Truncate)
            && file.write("#!/bin/sh\n" + script) >= 0
            && file.setPermissions(QFileDevice::ReadOwner | QFileDevice::WriteOwner | QFileDevice::ExeOwner);
    }
    bool normalHelpers()
    {
        return helper("espeak-ng", "/bin/cat > \"$READALOUD_TEST_OUTPUT.text\"\nprintf 'RIFF-fixture-audio'\n")
            && helper("paplay", "printf '%s\\n' \"$@\" > \"$READALOUD_TEST_OUTPUT.args\"\n/bin/cat > \"$READALOUD_TEST_OUTPUT\"\n");
    }
    QByteArray read(const QString &path)
    {
        QFile file(path);
        return file.open(QIODevice::ReadOnly) ? file.readAll() : QByteArray();
    }

private slots:
    void init()
    {
        QVERIFY(m_directory.isValid());
        m_oldPath = qgetenv("PATH");
        qputenv("PATH", m_directory.path().toUtf8());
        m_output = m_directory.path() + "/output";
        qputenv("READALOUD_TEST_OUTPUT", m_output.toUtf8());
        for (const auto &suffix : {"", ".text", ".args", ".started"}) QFile::remove(m_output + suffix);
        QVERIFY(normalHelpers());
    }
    void cleanup()
    {
        qputenv("PATH", m_oldPath);
        qunsetenv("READALOUD_TEST_OUTPUT");
    }
    void asyncPipelineAndDuplicateRequest()
    {
        ReadAloud reader;
        QSignalSpy errors(&reader, &ReadAloud::failed);
        reader.start("Zażółć", "pl", 165, "fixture-output");
        QVERIFY(reader.busy());
        QVERIFY(!QFile::exists(m_output));
        reader.start("Do not replace active speech", "en", 100, "other");
        QTRY_VERIFY_WITH_TIMEOUT(!reader.busy(), 5000);
        QCOMPARE(read(m_output), "RIFF-fixture-audio");
        QCOMPARE(read(m_output + ".text"), QString("Zażółć").toUtf8());
        QVERIFY(read(m_output + ".args").contains("--device=fixture-output"));
        QCOMPARE(errors.count(), 0);
    }
    void eventLoopRemainsResponsive()
    {
        QVERIFY(helper("espeak-ng", "/bin/cat >/dev/null\n/bin/sleep 0.2\nprintf 'audio'\n"));
        ReadAloud reader;
        reader.start("text", "en", 100, {});
        bool heartbeat = false;
        QTimer::singleShot(0, this, [&] { heartbeat = true; });
        QTRY_VERIFY(heartbeat);
        QVERIFY(reader.busy());
        QTRY_VERIFY_WITH_TIMEOUT(!reader.busy(), 5000);
    }
    void cancelBeforeStartupThenRestart()
    {
        ReadAloud reader;
        QSignalSpy errors(&reader, &ReadAloud::failed);
        reader.start("old", "pl", 165, {});
        reader.stop();
        QTRY_VERIFY_WITH_TIMEOUT(!reader.busy(), 5000);
        QVERIFY(!QFile::exists(m_output));
        QCOMPARE(errors.count(), 0);
        reader.start("new", "pl", 165, {});
        QTRY_VERIFY_WITH_TIMEOUT(!reader.busy(), 5000);
        QCOMPARE(read(m_output + ".text"), "new");
    }
    void cancelSynthesisDoesNotPlayPartialAudio()
    {
        QVERIFY(helper("espeak-ng", "/bin/cat >/dev/null\nprintf 'partial'\n: > \"$READALOUD_TEST_OUTPUT.started\"\nexec /bin/sleep 30\n"));
        ReadAloud reader;
        QSignalSpy errors(&reader, &ReadAloud::failed);
        reader.start("old", "pl", 165, {});
        QTRY_VERIFY(QFile::exists(m_output + ".started"));
        reader.stop();
        QTRY_VERIFY_WITH_TIMEOUT(!reader.busy(), 5000);
        QVERIFY(!QFile::exists(m_output));
        QCOMPARE(errors.count(), 0);
        QVERIFY(normalHelpers());
        reader.start("new", "pl", 165, {});
        QTRY_VERIFY_WITH_TIMEOUT(!reader.busy(), 5000);
        QCOMPARE(read(m_output), "RIFF-fixture-audio");
    }
    void cancelPlaybackThenRestart()
    {
        QVERIFY(helper("paplay", "/bin/cat > \"$READALOUD_TEST_OUTPUT\"\n: > \"$READALOUD_TEST_OUTPUT.started\"\nexec /bin/sleep 30\n"));
        ReadAloud reader;
        QSignalSpy errors(&reader, &ReadAloud::failed);
        reader.start("old", "pl", 165, {});
        QTRY_VERIFY(QFile::exists(m_output + ".started"));
        reader.stop();
        QTRY_VERIFY_WITH_TIMEOUT(!reader.busy(), 5000);
        QCOMPARE(errors.count(), 0);
        QVERIFY(normalHelpers());
        reader.start("new", "en", 100, {});
        QTRY_VERIFY_WITH_TIMEOUT(!reader.busy(), 5000);
        QCOMPARE(read(m_output + ".text"), "new");
    }
    void missingSynthesisCanBeRetried()
    {
        QVERIFY(QFile::remove(m_directory.path() + "/espeak-ng"));
        ReadAloud reader;
        QSignalSpy errors(&reader, &ReadAloud::failed);
        reader.start("old", "pl", 165, {});
        QTRY_VERIFY(!reader.busy());
        QCOMPARE(errors.count(), 1);
        QVERIFY(errors.first().first().toString().contains("eSpeak"));
        QVERIFY(!QFile::exists(m_output));
        QVERIFY(normalHelpers());
        reader.start("retry", "pl", 165, {});
        QTRY_VERIFY(!reader.busy());
        QCOMPARE(read(m_output + ".text"), "retry");
    }
    void missingPlaybackAndFailedHelpers_data()
    {
        QTest::addColumn<QString>("kind");
        QTest::newRow("missing-player") << "missing";
        QTest::newRow("synthesis-failure") << "synthesis";
        QTest::newRow("playback-failure") << "playback";
        QTest::newRow("empty-audio") << "empty";
        QTest::newRow("oversized-audio") << "oversized";
    }
    void missingPlaybackAndFailedHelpers()
    {
        QFETCH(QString, kind);
        if (kind == "missing") QVERIFY(QFile::remove(m_directory.path() + "/paplay"));
        if (kind == "synthesis") QVERIFY(helper("espeak-ng", "exit 2\n"));
        if (kind == "playback") QVERIFY(helper("paplay", "exit 2\n"));
        if (kind == "empty") QVERIFY(helper("espeak-ng", "/bin/cat >/dev/null\n"));
        if (kind == "oversized") QVERIFY(helper("espeak-ng", "/bin/cat >/dev/null\nexec /usr/bin/head -c 16000001 /dev/zero\n"));
        ReadAloud reader;
        QSignalSpy errors(&reader, &ReadAloud::failed);
        reader.start("text", "pl", 165, {});
        QTRY_VERIFY_WITH_TIMEOUT(!reader.busy(), 5000);
        QCOMPARE(errors.count(), 1);
    }
    void boundsTextAndStopsOnDestruction()
    {
        {
            ReadAloud reader;
            reader.start(QString(7000, QChar('a')), "pl", 165, {});
            QTRY_VERIFY(!reader.busy());
            QCOMPARE(read(m_output + ".text").size(), 6000);
        }
        QVERIFY(helper("espeak-ng", ": > \"$READALOUD_TEST_OUTPUT.started\"\nexec /bin/sleep 30\n"));
        QList<QPointer<QProcess>> processes;
        {
            ReadAloud reader;
            for (auto *process : reader.findChildren<QProcess *>()) processes.append(process);
            reader.start("cancel on destruction", "pl", 165, {});
            QTRY_VERIFY(QFile::exists(m_output + ".started"));
        }
        for (const auto &process : processes) QTRY_VERIFY(process.isNull());
    }
};

QTEST_GUILESS_MAIN(ReadAloudTest)
#include "readaloud_test.moc"
