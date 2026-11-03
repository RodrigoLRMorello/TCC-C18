package org.tcc.mutation;

import java.util.Arrays;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import org.pitest.coverage.TestInfo;
import org.pitest.mutationtest.MutationStatusTestPair;
import org.pitest.mutationtest.TimeoutLengthStrategy;
import org.pitest.mutationtest.engine.MutationIdentifier;
import org.pitest.mutationtest.execute.Reporter;
import org.pitest.mutationtest.execute.TimeOutDecoratedTestSource;
import org.pitest.testapi.Description;
import org.pitest.testapi.ResultCollector;
import org.pitest.testapi.TestUnit;
import org.pitest.util.ExitCode;

/** Native probes use the real PIT decorators and a safe timeout reporter. */
public final class TimeoutProbe {
    private static final class TimedOut extends RuntimeException { }

    private static final class ProbeReporter implements Reporter {
        private final boolean exit;
        ProbeReporter(boolean exit) { this.exit = exit; }
        public void describe(MutationIdentifier id) { }
        public void report(MutationIdentifier id, MutationStatusTestPair result) { }
        public void done(ExitCode code) {
            if (code != ExitCode.TIMEOUT) { throw new AssertionError(code); }
            System.out.println("NATIVE_TIMEOUT " + code.getCode());
            if (exit) { System.exit(code.getCode()); }
            throw new TimedOut();
        }
    }

    private static final class SleepingTest implements TestUnit {
        private final Description description;
        SleepingTest(String name) { description = new Description(name); }
        public Description getDescription() { return description; }
        public void execute(ResultCollector collector) {
            System.out.println("START " + description.getName());
            try { Thread.sleep(35000); }
            catch (InterruptedException error) { throw new RuntimeException(error); }
            System.out.println("END " + description.getName());
        }
    }

    public static void main(String[] arguments) {
        if (arguments[0].equals("load")) {
            new TimeOutDecoratedTestSource(duration -> 60000,
                    Arrays.<TestUnit>asList(), new ProbeReporter(false));
            System.out.println("AGENT_CLASS_LOAD_OK");
            return;
        }
        if (arguments[0].equals("clock")) {
            AtomicLong clock = new AtomicLong();
            Reporter reporter = new ProbeReporter(false);
            TimeOutDecoratedTestSource.TotalBudget budget =
                    new TimeOutDecoratedTestSource.TotalBudget(reporter, clock::get);
            if (budget.getAllowedTime(999999) != 60000) { throw new AssertionError(); }
            clock.set(TimeUnit.SECONDS.toNanos(40));
            if (budget.getAllowedTime(999999) != 20000) { throw new AssertionError(); }
            clock.set(TimeUnit.SECONDS.toNanos(60));
            try { budget.getAllowedTime(1); throw new AssertionError("No timeout"); }
            catch (TimedOut expected) { }
            budget = new TimeOutDecoratedTestSource.TotalBudget(reporter, clock::get);
            if (budget.getAllowedTime(1) != 60000) { throw new AssertionError("No reset"); }
            System.out.println("CLOCK_SHARED_BUDGET_AND_RESET_OK");
            return;
        }
        List<TestUnit> tests = Arrays.asList(new SleepingTest("first"), new SleepingTest("second"));
        TimeoutLengthStrategy perTest = duration -> 60000;
        TimeOutDecoratedTestSource source = new TimeOutDecoratedTestSource(
                perTest, tests, new ProbeReporter(true));
        List<TestInfo> infos = Arrays.asList(
                new TestInfo("Probe", "first", 35000, Optional.empty(), 1),
                new TestInfo("Probe", "second", 35000, Optional.empty(), 1));
        for (TestUnit test : source.translateTests(infos)) { test.execute(null); }
        throw new AssertionError("Two tests exceeded the total budget without timing out");
    }
}
