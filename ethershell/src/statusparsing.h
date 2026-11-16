#pragma once

#include <QRegularExpression>
#include <QSet>
#include <QString>
#include <QVariantList>
#include <QVariantMap>

namespace ShellStatus {

inline QVariantList windows(const QString &output, qint64 shellPid)
{
    static const QRegularExpression pattern(
        "^(0x[0-9a-fA-F]+)\\s+(-?\\d+)\\s+(\\d+)\\s+\\S+\\s+(.*)$");
    QVariantList rows;
    for (const auto &line : output.split('\n')) {
        const auto match = pattern.match(line);
        if (!match.hasMatch() || match.captured(3).toLongLong() == shellPid
            || match.captured(2).toInt() < 0)
            continue;
        rows.append(QVariantMap{{"id", match.captured(1)},
                                {"title", match.captured(4)},
                                {"desktop", match.captured(2)}});
    }
    return rows;
}

inline QVariantList networks(const QString &output)
{
    QVariantList rows;
    QSet<QString> seen;
    for (const auto &line : output.split('\n')) {
        const auto parts = line.split(':');
        if (parts.size() < 4)
            continue;
        const auto ssid = parts.mid(1, parts.size() - 3).join(':');
        if (ssid.isEmpty() || seen.contains(ssid))
            continue;
        seen.insert(ssid);
        rows.append(QVariantMap{{"active", parts[0] == "*"}, {"ssid", ssid},
                                {"signal", parts[parts.size() - 2]},
                                {"security", parts.last()}});
    }
    return rows;
}

inline QVariantList displays(const QString &output)
{
    static const QRegularExpression pattern("^(\\S+) (connected|disconnected)(.*)$");
    QVariantList rows;
    for (const auto &line : output.split('\n')) {
        const auto match = pattern.match(line);
        if (match.hasMatch())
            rows.append(QVariantMap{{"name", match.captured(1)},
                                    {"connected", match.captured(2) == "connected"},
                                    {"detail", match.captured(3)}});
    }
    return rows;
}

} // namespace ShellStatus
