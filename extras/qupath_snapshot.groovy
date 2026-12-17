/**
 * Saves the picture of the current QuPath viewer (image + overlay, without menus) to the research log:
 *   Research_Log/screens/<date>/<time>_app_QuPath.png  and one line in  Research_Log/captures.jsonl
 *
 * NOT TESTED IN A REAL QUPATH: it was written on a computer without QuPath or Groovy. It is meant for QuPath 0.5-0.7.
 * Try it once by hand and look at the saved picture before relying on it.
 *
 * Use: open it in QuPath's script editor and press Run, or call it at the end of your own script:
 *   run(new File("C:/path/to/qupath_snapshot.groovy"))
 *
 * Use this for a clean picture of the tissue and detections. To picture the whole QuPath window from outside:
 *   python Research_Log/tools/rlog.py shot QuPath --note "after detection"
 */
import com.google.gson.GsonBuilder
import javafx.application.Platform
import qupath.lib.gui.QuPathGUI
import qupath.lib.gui.tools.GuiTools

import javax.imageio.ImageIO
import java.nio.charset.StandardCharsets
import java.nio.file.Files
import java.nio.file.StandardOpenOption
import java.security.MessageDigest
import java.time.ZonedDateTime
import java.time.format.DateTimeFormatter
import java.util.concurrent.FutureTask
import java.util.concurrent.TimeUnit

// ---- settings
String researchLog = ""      // full path of Research_Log; empty: look next to the QuPath project and in the folders above it
String note = ""             // what the picture shows
// ----

/** The folder Research_Log beside `start` or beside one of its parents, or null. */
File findLog(File start) {
    for (File dir = start; dir != null; dir = dir.getParentFile()) {
        File log = new File(dir, "Research_Log")
        if (new File(log, "tools").isDirectory())
            return log
    }
    return null
}

try {
    def gui = QuPathGUI.getInstance()
    def viewer = gui?.getViewer()
    if (viewer == null || viewer.getImageData() == null) {
        println "qupath_snapshot: no image is open, nothing saved"
        return
    }
    File projectFile = gui.getProject()?.getPath()?.toFile()
    File log = researchLog ? new File(researchLog) : findLog(projectFile?.getParentFile())
    if (log == null || !log.isDirectory()) {
        println "qupath_snapshot: Research_Log not found, set researchLog at the top of this script"
        return
    }

    // the viewer may only be drawn on the JavaFX thread; scripts normally run on another one
    def task = new FutureTask({ GuiTools.makeViewerSnapshot(viewer) } as java.util.concurrent.Callable)
    if (Platform.isFxApplicationThread()) task.run() else Platform.runLater(task)
    def picture = task.get(20, TimeUnit.SECONDS)

    def now = ZonedDateTime.now()
    String day = now.format(DateTimeFormatter.ofPattern("yyyy-MM-dd"))
    File folder = new File(log, "screens/" + day)
    folder.mkdirs()
    String base = now.format(DateTimeFormatter.ofPattern("HHmmss")) + "_app_QuPath"
    File file = new File(folder, base + ".png")
    for (int n = 2; !file.createNewFile(); n++)          // false when the name is taken: never overwrite
        file = new File(folder, base + "-" + n + ".png")
    if (!ImageIO.write(picture, "png", file)) {
        file.delete()
        println "qupath_snapshot: the picture could not be written"
        return
    }

    def record = [
            ts        : now.format(DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ssxxx")),
            path      : "screens/" + day + "/" + file.getName(),
            app       : "QuPath",
            title     : viewer.getImageData().getServer().getMetadata().getName(),
            trigger   : "qupath",
            note      : note,
            session_id: System.getenv("CLAUDE_CODE_SESSION_ID") ?: "",
            sha256    : MessageDigest.getInstance("SHA-256").digest(file.bytes).encodeHex().toString()
    ]
    String line = new GsonBuilder().disableHtmlEscaping().create().toJson(record) + "\n"
    Files.write(new File(log, "captures.jsonl").toPath(), line.getBytes(StandardCharsets.UTF_8),
            StandardOpenOption.CREATE, StandardOpenOption.APPEND)
    println "qupath_snapshot: saved " + file
} catch (Throwable t) {
    println "qupath_snapshot: nothing recorded: " + t       // never stop the analysis script that called this
}
