#include "galleryindex.h"
#include <QDateTime>
#include <QDir>
#include <QFile>
#include <QSemaphore>
#include <QSignalSpy>
#include <QTemporaryDir>
#include <QThread>
#include <QTimer>
#include <QtTest>

class GalleryIndexTest : public QObject {
    Q_OBJECT
    bool picture(const QString &path, qint64 time)
    {
        if (!QDir().mkpath(QFileInfo(path).absolutePath())) return false;
        QFile file(path);
        return file.open(QIODevice::WriteOnly) && file.write("fixture") >= 0 && file.flush()
            && file.setFileTime(QDateTime::fromSecsSinceEpoch(time), QFileDevice::FileModificationTime);
    }
    static GalleryCancel token() { return std::make_shared<std::atomic_bool>(false); }
    static GalleryResult row(const QString &path) { return {{QVariantMap{{"path", path}}}, false, {}}; }

private slots:
    void recursiveOrderAndScreenshotFolder()
    {
        QTemporaryDir dir;
        QVERIFY(picture(dir.path() + "/old.png", 100));
        QVERIFY(picture(dir.path() + "/Screenshots/new.PNG", 300));
        QVERIFY(picture(dir.path() + "/Screenshots-other/other.png", 200));
        QVERIFY(picture(dir.path() + "/ignored.txt", 400));
        const auto result = scanGallery(dir.path(), token());
        QVERIFY(result.error.isEmpty());
        QCOMPARE(result.images.size(), 3);
        QCOMPARE(result.images[0].toMap().value("name").toString(), "new.PNG");
        QVERIFY(result.images[0].toMap().value("screenshot").toBool());
        QVERIFY(!result.images[1].toMap().value("screenshot").toBool());
        QCOMPARE(result.images[2].toMap().value("name").toString(), "old.png");
        QVERIFY(!result.limited);
    }
    void newestImagesAreBoundedAndTiesDeterministic()
    {
        QTemporaryDir dir;
        for (int i = 0; i < 20; ++i)
            QVERIFY(picture(dir.path() + QString("/%1.png").arg(i, 2, 10, QChar('0')), 100 + i));
        auto result = scanGallery(dir.path(), token(), 3);
        QCOMPARE(result.images.size(), 3);
        QVERIFY(result.limited);
        QCOMPARE(result.images[0].toMap().value("name").toString(), "19.png");
        QCOMPARE(result.images[2].toMap().value("name").toString(), "17.png");
        QVERIFY(picture(dir.path() + "/a.png", 500));
        QVERIFY(picture(dir.path() + "/b.png", 500));
        result = scanGallery(dir.path(), token(), 1);
        QCOMPARE(result.images[0].toMap().value("name").toString(), "a.png");
    }
    void cancellationAndTraversalLimit()
    {
        QTemporaryDir dir;
        for (int i = 0; i < 5; ++i) QVERIFY(picture(dir.path() + QString("/%1.png").arg(i), 100));
        auto canceled = token();
        canceled->store(true);
        QVERIFY(scanGallery(dir.path(), canceled).images.isEmpty());
        const auto partial = scanGallery(dir.path(), token(), 20, 2);
        QVERIFY(partial.limited);
        QCOMPARE(partial.images.size(), 2);
    }
    void newLibraryAndInvalidPath()
    {
        QTemporaryDir dir;
        const auto fresh = dir.path() + "/Pictures";
        const auto empty = scanGallery(fresh, token());
        QVERIFY(QDir(fresh).exists());
        QVERIFY(empty.error.isEmpty());
        QVERIFY(empty.images.isEmpty());
        const auto file = dir.path() + "/not-a-directory";
        QVERIFY(picture(file, 100));
        QVERIFY(!scanGallery(file, token()).error.isEmpty());
    }
    void workerDoesNotBlockGuiAndOnlyLatestScanPublishes()
    {
        std::atomic_bool entered{false};
        GalleryIndex index(nullptr, [&](const QString &path, const GalleryCancel &cancel) {
            if (path == "old") {
                entered = true;
                while (!cancel->load()) QThread::msleep(1);
            }
            return row(path);
        });
        QSignalSpy changed(&index, &GalleryIndex::imagesChanged);
        index.scan("old");
        bool heartbeat = false;
        QTimer::singleShot(0, this, [&] { heartbeat = true; });
        QTRY_VERIFY(heartbeat && entered.load());
        QVERIFY(index.busy());
        index.scan("intermediate");
        index.scan("latest");
        QTRY_VERIFY(!index.busy());
        QCOMPARE(index.images(), row("latest").images);
        QCOMPARE(changed.count(), 1);
    }
    void queuedObsoleteResultAndExplicitCancelKeepExistingImages()
    {
        QSemaphore completed;
        GalleryIndex index(nullptr, [&](const QString &path, const GalleryCancel &) {
            completed.release();
            return row(path);
        });
        index.scan("existing");
        QTRY_VERIFY(!index.busy());
        completed.acquire();
        QSignalSpy changed(&index, &GalleryIndex::imagesChanged);
        index.scan("obsolete");
        QVERIFY(completed.tryAcquire(1, 2000));
        index.cancel();
        QVERIFY(!index.busy());
        QTest::qWait(20);
        QCOMPARE(index.images(), row("existing").images);
        QCOMPARE(changed.count(), 0);
        index.scan("new");
        QTRY_VERIFY(!index.busy());
        QCOMPARE(index.images(), row("new").images);
    }
    void failuresPreserveLastGoodListAndIdenticalResultsDoNotResetIt()
    {
        GalleryIndex index(nullptr, [](const QString &path, const GalleryCancel &) {
            if (path == "failure") return GalleryResult{{}, false, "Unreadable library"};
            return row("same");
        });
        index.scan("first");
        QTRY_VERIFY(!index.busy());
        QSignalSpy changed(&index, &GalleryIndex::imagesChanged);
        index.scan("second");
        QTRY_VERIFY(!index.busy());
        QCOMPARE(changed.count(), 0);
        index.scan("failure");
        QTRY_VERIFY(!index.busy());
        QCOMPARE(index.images(), row("same").images);
        QVERIFY(!index.error().isEmpty());
        index.scan("retry");
        QTRY_VERIFY(!index.busy());
        QVERIFY(index.error().isEmpty());
    }
    void destructionCancelsWorker()
    {
        std::atomic_bool entered{false}, canceled{false};
        {
            GalleryIndex index(nullptr, [&](const QString &, const GalleryCancel &cancel) {
                entered = true;
                while (!cancel->load()) QThread::msleep(1);
                canceled = true;
                return GalleryResult{};
            });
            index.scan("fixture");
            QTRY_VERIFY(entered.load());
        }
        QVERIFY(canceled.load());
    }
};

QTEST_GUILESS_MAIN(GalleryIndexTest)
#include "galleryindex_test.moc"
