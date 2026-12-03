package dev.ticketrush.retry;

import org.testng.IAnnotationTransformer;
import org.testng.annotations.ITestAnnotation;

import java.lang.reflect.Constructor;
import java.lang.reflect.Method;

/** Listed in suites/retry.xml: attaches RetryOnFail to every @Test, without touching the tests. */
public class RetryEverything implements IAnnotationTransformer {

    @Override
    @SuppressWarnings("rawtypes")
    public void transform(ITestAnnotation test, Class testClass, Constructor constructor, Method method) {
        test.setRetryAnalyzer(RetryOnFail.class);
    }
}
