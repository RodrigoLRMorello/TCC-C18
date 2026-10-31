package a;

public class Foo {
    public static int choose(int value) {
        if (value < 3) {
            return value + 2;
        }
        if (value == 3) {
            return value - 1;
        }
        return value * 2;
    }

    public static int arithmetic(int left, int right) {
        return (left / right) + (left % right) + (left & right)
            + (left | right) + (left ^ right) + (left << right)
            + (left >> right) + (left >>> right);
    }

    public static int increment(int value) {
        value++;
        return value;
    }

    public static int negate(int value) {
        return -value;
    }

    public static boolean positive(int value) {
        return value > 0;
    }

    public static boolean literal() {
        boolean value = true;
        return value;
    }

    public static String text() {
        return "fixture";
    }

    public static Object identity(Object value) {
        return value;
    }

    private static int state;

    private static void store(int value) {
        state = value;
    }

    public static int effect(int value) {
        store(value);
        return state;
    }

    public static class Inner {
        public int value(int input) {
            return input - 1;
        }
    }
}
