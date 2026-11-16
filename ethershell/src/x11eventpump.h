#pragma once

#include <QObject>
#include <functional>

class X11EventPump final : public QObject {
    Q_OBJECT
public:
    X11EventPump(void *display, std::function<void()> dispatch);

private:
    void drain();
    void *m_display;
    std::function<void()> m_dispatch;
    bool m_draining = false;
};
