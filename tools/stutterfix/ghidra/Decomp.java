// Decompile the functions containing the given addresses into decomp/<addr>.c
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.address.*;
import java.io.*;
public class Decomp extends GhidraScript {
  public void run() throws Exception {
    String[] a = getScriptArgs();
    String outDir = a[0];
    DecompInterface di = new DecompInterface(); di.openProgram(currentProgram);
    for (int i = 1; i < a.length; i++) {
      Address ad = toAddr(Long.parseLong(a[i].replace("0x",""),16));
      Function f = getFunctionContaining(ad);
      if (f == null) { f = createFunction(ad, null); }
      if (f == null) { println("no func at " + a[i]); continue; }
      DecompileResults r = di.decompileFunction(f, 120, monitor);
      try (PrintWriter w = new PrintWriter(new File(outDir, a[i] + ".c"))) {
        w.println("// " + f.getName() + " @ " + f.getEntryPoint());
        w.println(r.getDecompiledFunction() != null ? r.getDecompiledFunction().getC() : r.getErrorMessage());
      }
    }
  }
}
