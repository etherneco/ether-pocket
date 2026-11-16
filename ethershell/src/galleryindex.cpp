#include "galleryindex.h"

#include <QDateTime>
#include <QDir>
#include <QDirIterator>
#include <QFileInfo>
#include <QImageReader>
#include <QRunnable>
#include <QSet>
#include <QUrl>
#include <algorithm>
#include <queue>
#include <vector>

namespace {
struct ImageFile {
    QString path;
    QDateTime modified;
};

bool newestFirst(const ImageFile &a, const ImageFile &b)
{
    if (a.modified != b.modified) return a.modified > b.modified;
    return a.path < b.path;
}
}

GalleryResult scanGallery(const QString &pictures, const GalleryCancel &cancel,
                          int maxImages, int maxEntries)
{
    GalleryResult result;
    if (cancel->load() || pictures.isEmpty()) return result;
    if (!QDir(pictures).exists() && !QDir().mkpath(pictures)) {
        result.error = "Nie można utworzyć folderu Obrazy.";
        return result;
    }
    const QFileInfo root(pictures);
    if (!root.isDir() || !root.isReadable()) {
        result.error = "Nie można odczytać folderu Obrazy.";
        return result;
    }
    if (maxImages <= 0 || maxEntries <= 0) {
        result.limited = true;
        return result;
    }
    QSet<QByteArray> formats;
    for (const auto &format : QImageReader::supportedImageFormats()) formats.insert(format);
    // The oldest retained image is at the top. Memory depends on the display
    // limit, rather than on the number of files in the picture library.
    std::priority_queue<ImageFile, std::vector<ImageFile>, decltype(&newestFirst)> files(newestFirst);
    QDirIterator it(pictures, QDir::AllEntries | QDir::NoDotAndDotDot | QDir::Readable,
                    QDirIterator::Subdirectories);
    int visited = 0;
    while (!cancel->load() && it.hasNext()) {
        if (visited++ >= maxEntries) {
            result.limited = true;
            break;
        }
        it.next();
        const auto info = it.fileInfo();
        if (!info.isFile() || !formats.contains(info.suffix().toLower().toLatin1())) continue;
        ImageFile image{info.absoluteFilePath(), info.lastModified()};
        if (int(files.size()) < maxImages) {
            files.push(std::move(image));
        } else {
            result.limited = true;
            if (newestFirst(image, files.top())) {
                files.pop();
                files.push(std::move(image));
            }
        }
    }
    if (cancel->load()) return {};
    std::vector<ImageFile> ordered;
    ordered.reserve(files.size());
    while (!files.empty()) {
        ordered.push_back(files.top());
        files.pop();
    }
    std::sort(ordered.begin(), ordered.end(), newestFirst);
    const auto screenshots = QDir(pictures).absoluteFilePath("Screenshots/");
    for (const auto &image : ordered) {
        if (cancel->load()) return {};
        const QFileInfo info(image.path);
        result.images.append(QVariantMap{{"name", info.fileName()},
            {"url", QUrl::fromLocalFile(image.path)}, {"path", image.path},
            {"date", image.modified.toString("dd.MM.yyyy HH:mm")},
            {"screenshot", image.path.startsWith(screenshots)}});
    }
    return result;
}

GalleryIndex::GalleryIndex(QObject *parent, Scanner scanner)
    : QObject(parent), m_scanner(std::move(scanner))
{
    if (!m_scanner) m_scanner = [](const QString &path, const GalleryCancel &cancel) {
        return scanGallery(path, cancel);
    };
    m_pool.setMaxThreadCount(1);
}

GalleryIndex::~GalleryIndex()
{
    if (m_cancel) m_cancel->store(true);
    m_pool.clear();
    // Workers only post their result; they never wait for the GUI thread.
    m_pool.waitForDone();
}

void GalleryIndex::scan(const QString &pictures)
{
    if (m_cancel) m_cancel->store(true);
    m_pool.clear();
    const auto generation = ++m_generation;
    const auto cancel = m_cancel = std::make_shared<std::atomic_bool>(false);
    m_busy = true;
    m_error.clear();
    emit stateChanged();
    m_pool.start(QRunnable::create([this, pictures, generation, cancel] {
        auto result = m_scanner(pictures, cancel);
        if (cancel->load()) return;
        QMetaObject::invokeMethod(this, [this, generation, result = std::move(result)] {
            if (generation != m_generation) return;
            const bool changed = result.error.isEmpty() && m_images != result.images;
            if (changed) {
                m_images = result.images;
            }
            m_error = result.error;
            m_limited = result.limited;
            m_busy = false;
            if (changed) emit imagesChanged();
            emit stateChanged();
        }, Qt::QueuedConnection);
    }));
}

void GalleryIndex::cancel()
{
    if (m_cancel) m_cancel->store(true);
    m_pool.clear();
    ++m_generation;
    if (m_busy) {
        m_busy = false;
        emit stateChanged();
    }
}
