#include "x11eventpump.h"
#include <QEventLoop>
#include <QTimer>
#include <QtTest>
#include <X11/Xlib.h>

class X11EventPumpTest : public QObject {
    Q_OBJECT
    Display *m_display = nullptr;
    void runLoop(QEventLoop &loop) {
        QTimer::singleShot(1500, &loop, &QEventLoop::quit);
        loop.exec();
    }
private slots:
    void init() {
        m_display = XOpenDisplay(nullptr);
        if (!m_display) QSKIP("Run under xvfb-run or an isolated X11 display");
        XSync(m_display, True);
    }
    void cleanup() {
        if (m_display) XCloseDisplay(m_display);
        m_display = nullptr;
    }
    void dispatchesAlreadyBufferedEventsBeforeSleeping() {
        QEventLoop loop;
        int count = 0;
        X11EventPump pump(m_display, [&] {
            while (XPending(m_display)) {
                XEvent event;
                XNextEvent(m_display, &event);
                ++count;
            }
            loop.quit();
        });
        XEvent event{};
        event.type = ClientMessage;
        XPutBackEvent(m_display, &event);
        runLoop(loop);
        QCOMPARE(count, 1);
    }
    void synchronousReplyCannotStrandInput() {
        const auto window = XCreateSimpleWindow(m_display, DefaultRootWindow(m_display), 0, 0, 1, 1, 0, 0, 0);
        XEvent event{};
        event.xclient.type = ClientMessage;
        event.xclient.window = window;
        event.xclient.format = 32;
        XSendEvent(m_display, window, False, NoEventMask, &event);
        XSync(m_display, False); // Reads the event into Xlib while waiting for the reply.
        QVERIFY(XEventsQueued(m_display, QueuedAlready) > 0);
        QEventLoop loop;
        int count = 0;
        X11EventPump pump(m_display, [&] {
            while (XPending(m_display)) {
                XEvent received;
                XNextEvent(m_display, &received);
                if (received.type == ClientMessage) ++count;
            }
            loop.quit();
        });
        runLoop(loop);
        QCOMPARE(count, 1);
        XDestroyWindow(m_display, window);
    }
    void incomingSocketEventsAreDispatched() {
        const auto window = XCreateSimpleWindow(m_display, DefaultRootWindow(m_display), 0, 0, 1, 1, 0, 0, 0);
        XSync(m_display, False);
        auto *sender = XOpenDisplay(nullptr);
        QVERIFY(sender);
        QEventLoop loop;
        int count = 0;
        X11EventPump pump(m_display, [&] {
            while (XPending(m_display)) {
                XEvent event;
                XNextEvent(m_display, &event);
                if (event.type == ClientMessage) ++count;
            }
            loop.quit();
        });
        QTimer::singleShot(0, this, [&, sender] {
            XEvent event{};
            event.xclient.type = ClientMessage;
            event.xclient.window = window;
            event.xclient.format = 32;
            XSendEvent(sender, window, False, NoEventMask, &event);
            XFlush(sender);
        });
        runLoop(loop);
        QCOMPARE(count, 1);
        XCloseDisplay(sender);
        XDestroyWindow(m_display, window);
    }
    void deletingPumpDisconnectsDispatcher() {
        int count = 0;
        { X11EventPump pump(m_display, [&] { ++count; }); }
        XEvent event{};
        event.type = ClientMessage;
        XPutBackEvent(m_display, &event);
        QEventLoop loop;
        QTimer::singleShot(10, &loop, &QEventLoop::quit);
        loop.exec();
        QCOMPARE(count, 0);
    }
};

QTEST_GUILESS_MAIN(X11EventPumpTest)
#include "x11eventpump_test.moc"
