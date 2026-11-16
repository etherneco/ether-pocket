#include "statusparsing.h"
#include <QtTest>

class StatusParsingTest : public QObject {
    Q_OBJECT

private slots:
    void windowFiltering()
    {
        const auto rows = ShellStatus::windows(
            "0x001 0 42 host Shell window\n"
            "0x002 -1 43 host Sticky panel\n"
            "0x003 2 44 host Document with spaces\n"
            "invalid output\n", 42);
        QCOMPARE(rows.size(), 1);
        const auto row = rows.first().toMap();
        QCOMPARE(row.value("id").toString(), "0x003");
        QCOMPARE(row.value("title").toString(), "Document with spaces");
        QCOMPARE(row.value("desktop").toString(), "2");
    }

    void networkNamesAndDuplicates()
    {
        const auto rows = ShellStatus::networks(
            "*:Office:WiFi:80:WPA2\n:Office:WiFi:60:WPA2\n"
            ":Guest:40:\n::0:\nbroken\n");
        QCOMPARE(rows.size(), 2);
        QCOMPARE(rows[0].toMap().value("ssid").toString(), "Office:WiFi");
        QVERIFY(rows[0].toMap().value("active").toBool());
        QCOMPARE(rows[1].toMap().value("ssid").toString(), "Guest");
        QCOMPARE(rows[1].toMap().value("security").toString(), "");
    }

    void displayConnections()
    {
        const auto rows = ShellStatus::displays(
            "Screen 0: minimum 8 x 8\n"
            "DSI-1 connected primary 1440x3120+0+0\n"
            "DP-1 disconnected (normal left inverted right x axis y axis)\n"
            "   1920x1080 60.00\n");
        QCOMPARE(rows.size(), 2);
        QVERIFY(rows[0].toMap().value("connected").toBool());
        QVERIFY(!rows[1].toMap().value("connected").toBool());
        QCOMPARE(rows[0].toMap().value("detail").toString(), " primary 1440x3120+0+0");
    }

    void emptyStatus()
    {
        QVERIFY(ShellStatus::windows("", 42).isEmpty());
        QVERIFY(ShellStatus::networks("").isEmpty());
        QVERIFY(ShellStatus::displays("").isEmpty());
    }
};

QTEST_GUILESS_MAIN(StatusParsingTest)
#include "statusparsing_test.moc"
