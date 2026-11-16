#pragma once

#include <QObject>
#include <QThreadPool>
#include <QVariantList>
#include <atomic>
#include <functional>
#include <memory>

struct GalleryResult {
    QVariantList images;
    bool limited = false;
    QString error;
};

using GalleryCancel = std::shared_ptr<std::atomic_bool>;
GalleryResult scanGallery(const QString &pictures, const GalleryCancel &cancel,
                          int maxImages = 2000, int maxEntries = 100000);

class GalleryIndex final : public QObject {
    Q_OBJECT
public:
    using Scanner = std::function<GalleryResult(const QString &, const GalleryCancel &)>;
    explicit GalleryIndex(QObject *parent = nullptr, Scanner scanner = {});
    ~GalleryIndex() override;
    QVariantList images() const { return m_images; }
    bool busy() const { return m_busy; }
    bool limited() const { return m_limited; }
    QString error() const { return m_error; }
    void scan(const QString &pictures);
    void cancel();

signals:
    void imagesChanged();
    void stateChanged();

private:
    Scanner m_scanner;
    QThreadPool m_pool;
    GalleryCancel m_cancel;
    quint64 m_generation = 0;
    QVariantList m_images;
    bool m_busy = false;
    bool m_limited = false;
    QString m_error;
};
