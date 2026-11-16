#include "x11eventpump.h"
#include <QAbstractEventDispatcher>
#include <QScopedValueRollback>
#include <QSocketNotifier>
#include <X11/Xlib.h>

X11EventPump::X11EventPump(void *display, std::function<void()> dispatch)
    : m_display(display), m_dispatch(std::move(dispatch))
{
    auto *d = static_cast<Display *>(display);
    auto *socket = new QSocketNotifier(ConnectionNumber(d), QSocketNotifier::Read, this);
    connect(socket, &QSocketNotifier::activated, this, [this] { drain(); });
    // A synchronous Xlib reply can drain the socket and leave input in Xlib's
    // own queue. The fd will then stay silent: dispatch that input before Qt
    // sleeps, without issuing another X request or waking a periodic timer.
    connect(QAbstractEventDispatcher::instance(), &QAbstractEventDispatcher::aboutToBlock,
            this, [this, d] {
        if (XEventsQueued(d, QueuedAlready)) drain();
    });
}

void X11EventPump::drain()
{
    if (m_draining) return;
    QScopedValueRollback<bool> guard(m_draining, true);
    m_dispatch();
}
