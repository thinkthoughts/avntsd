import com.avntsd.expr.Expr;
import com.avntsd.ir.Ir;
import com.avntsd.json.Json;
import com.avntsd.rules.Rule;
import com.avntsd.solver.SolverBackend;
import com.avntsd.solver.SolverResult;
import com.avntsd.solver.SolverStatus;
import com.avntsd.symbolic.SymbolicVerifier;
import java.util.*;

/**
 * RLT-AVNT-001D: drives the public verifier API with a scripted backend and prints, for each case,
 * every query the backend received next to the result the verifier returned. It makes no judgement;
 * rlt-avnt-query-reporting.py holds the registered expectations.
 */
final class RltAvntQueryLedgerProbe {
    private static final Ir.Loc LOC = new Ir.Loc(1, 1);
    private static final Ir.ValueType INT = Ir.ValueType.integer("int", 32, true);

    /** Answers queries in the scripted order; a query beyond the script is an error in the experiment. */
    private static final class Scripted implements SolverBackend {
        final Deque<SolverStatus> answers; final List<Map<String, Object>> received = new ArrayList<>();
        Scripted(String script) {
            answers = new ArrayDeque<>();
            for (String s : script.split(",")) if (!s.isBlank()) answers.add(SolverStatus.valueOf(s.trim()));
        }
        public String id() { return "scripted"; }
        public long timeoutMs() { return 1000; }
        public SolverResult check(Set<String> variables, String assertion, boolean model) { return next(assertion); }
        public SolverResult checkScript(String script) { return next(script); }
        private SolverResult next(String smt) {
            if (answers.isEmpty()) throw new AssertionError("unregistered extra query: " + smt);
            SolverStatus s = answers.poll();
            received.add(Map.of("smt", smt, "status", s.name()));
            return new SolverResult(s, s == SolverStatus.SAT ? "(model)" : null, s.name(), 7, "scripted-1");
        }
    }

    private static Expr n(long v) { return new Expr.Num(v); }
    private static Expr v(String s) { return new Expr.Var(s); }
    private static Expr op(String o, Expr a, Expr b) { return new Expr.Bin(o, a, b); }

    private static Ir.Function function(boolean typed, Ir.Block... blocks) {
        Map<String, Ir.Block> map = new LinkedHashMap<>();
        for (Ir.Block b : blocks) map.put(b.id(), b);
        return typed ? new Ir.Function("f", List.of("x"), "b0", map, LOC, Map.of("x", INT), INT)
                     : new Ir.Function("f", List.of("x"), "b0", map, LOC);
    }
    private static Ir.Block ret(String id, Expr e, int line) { return new Ir.Block(id, List.of(), new Ir.Return(e, new Ir.Loc(line, 1))); }
    private static Ir.Function single(boolean typed) { return function(typed, ret("b0", op("+", v("x"), n(1)), 2)); }
    private static Ir.Function loop(boolean typed) { return function(typed, new Ir.Block("b0", List.of(), new Ir.Goto("b0", LOC))); }
    private static Ir.Function branch(Expr second) {
        return function(true, new Ir.Block("b0", List.of(), new Ir.Branch(op("<", v("x"), n(4)), "b1", "b2", LOC)),
            ret("b1", op("+", v("x"), n(1)), 2), ret("b2", second, 3));
    }

    private static final Expr WHEN = op("&&", op(">=", v("x"), n(0)), op("<=", v("x"), n(8)));
    private static final Expr REQUIRE = op("<=", v("result"), n(9));
    /** Outside the supported int literal range, so the typed encoder rejects it after earlier queries ran. */
    private static final Expr UNENCODABLE = op("<=", v("result"), n(3000000000L));

    private static void run(String id, Ir.Function f, String at, Expr when, Expr require, String answers) {
        Rule rule = new Rule("R", "f", at, when, require, "V", List.of("path"), "r.rule", 1);
        Ir.Module module = new Ir.Module("m", "m.cpp", List.of(f), "m.avir.json", "abc");
        Scripted solver = new Scripted(answers);
        SymbolicVerifier.Result r = SymbolicVerifier.verify(module, f, rule, solver);
        List<Object> ledger = new ArrayList<>();
        for (SymbolicVerifier.SolverQuery q : r.solverQueries())
            ledger.add(Map.of("phase", q.phase(), "path", q.path(), "status", q.status(), "smt", q.smt()));
        Map<String, Object> rest = new LinkedHashMap<>();
        rest.put("status", r.status().name()); rest.put("solverStatus", r.solverStatus());
        rest.put("classification", r.classification()); rest.put("message", r.message());
        rest.put("function", r.function()); rest.put("ruleId", r.ruleId()); rest.put("line", r.line());
        rest.put("path", r.path()); rest.put("counterexampleModel", String.valueOf(r.counterexampleModel()));
        rest.put("smtQuery", String.valueOf(r.smtQuery())); rest.put("pathsChecked", r.pathsChecked());
        rest.put("explorationComplete", r.explorationComplete()); rest.put("solverTimeMs", r.solverTimeMs());
        rest.put("solverVersion", r.solverVersion()); rest.put("assumptions", r.assumptions());
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("id", id); out.put("unusedAnswers", solver.answers.size());
        out.put("received", solver.received); out.put("ledger", ledger); out.put("result", rest);
        System.out.println(Json.write(out, false));
    }

    public static void main(String[] args) {
        Expr minus = op("-", v("x"), n(1)), divide = op("/", v("x"), n(2));
        Expr entry = op(">=", v("x"), n(0)), offParameter = op(">=", v("other"), n(0));
        // Clang-typed path.
        run("typed-verified", single(true), "return", WHEN, REQUIRE, "SAT,SAT,UNSAT,UNSAT");
        run("typed-no-when", single(true), "return", null, REQUIRE, "SAT,UNSAT,UNSAT");
        run("typed-when-unsat", single(true), "return", WHEN, REQUIRE, "UNSAT");
        for (String s : List.of("UNKNOWN", "TIMEOUT", "UNAVAILABLE", "ERROR"))
            run("typed-when-" + s.toLowerCase(Locale.ROOT), single(true), "return", WHEN, REQUIRE, s);
        run("typed-when-non-parameter", single(true), "return", offParameter, REQUIRE, "");
        run("typed-when-may-overflow", single(true), "return", op(">=", op("+", v("x"), n(1)), n(0)), REQUIRE, "");
        run("typed-property-violation", single(true), "return", WHEN, REQUIRE, "SAT,SAT,UNSAT,SAT");
        run("typed-signed-overflow", single(true), "return", WHEN, REQUIRE, "SAT,SAT,SAT");
        run("typed-path-infeasible", single(true), "return", WHEN, REQUIRE, "SAT,UNSAT");
        run("typed-path-timeout", single(true), "return", WHEN, REQUIRE, "SAT,TIMEOUT");
        run("typed-overflow-unknown", single(true), "return", WHEN, REQUIRE, "SAT,SAT,UNKNOWN");
        run("typed-property-unknown", single(true), "return", WHEN, REQUIRE, "SAT,SAT,UNSAT,UNKNOWN");
        run("typed-two-returns", branch(minus), "return", WHEN, REQUIRE, "SAT,SAT,UNSAT,UNSAT,SAT,UNSAT,UNSAT");
        run("typed-two-returns-first-violates", branch(minus), "return", WHEN, REQUIRE, "SAT,SAT,UNSAT,SAT");
        run("typed-two-returns-second-overflows", branch(minus), "return", WHEN, REQUIRE, "SAT,SAT,UNSAT,UNSAT,SAT,SAT");
        run("typed-entry-verified", single(true), "entry", WHEN, entry, "SAT,UNSAT");
        run("typed-entry-violation", single(true), "entry", WHEN, entry, "SAT,SAT");
        run("typed-entry-timeout", single(true), "entry", WHEN, entry, "SAT,TIMEOUT");
        run("typed-entry-no-when", single(true), "entry", null, entry, "UNSAT");
        run("typed-entry-unencodable", single(true), "entry", WHEN, op("<=", v("x"), n(3000000000L)), "SAT");
        run("typed-no-return-path", loop(true), "return", WHEN, REQUIRE, "SAT");
        run("typed-unencodable-property", single(true), "return", WHEN, UNENCODABLE, "SAT,SAT,UNSAT");
        run("typed-unencodable-second-path", branch(divide), "return", WHEN, REQUIRE, "SAT,SAT,UNSAT,UNSAT");
        run("typed-unencodable-no-when", single(true), "return", null, UNENCODABLE, "SAT,UNSAT");
        // Untyped mathematical-integer path.
        run("untyped-verified", single(false), "return", WHEN, REQUIRE, "SAT,SAT,UNSAT");
        run("untyped-violation", single(false), "return", WHEN, REQUIRE, "SAT,SAT,SAT");
        run("untyped-when-unsat", single(false), "return", WHEN, REQUIRE, "UNSAT");
        run("untyped-when-timeout", single(false), "return", WHEN, REQUIRE, "TIMEOUT");
        run("untyped-entry-verified", single(false), "entry", WHEN, entry, "SAT,UNSAT");
        run("untyped-entry-non-parameter", single(false), "entry", WHEN, offParameter, "SAT");
        run("untyped-no-return-path", loop(false), "return", WHEN, REQUIRE, "SAT");
    }
}
