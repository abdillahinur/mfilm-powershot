/* GPL-2.0-or-later. AppKit host for the original film OS surface. */
#import <Cocoa/Cocoa.h>
#include "fos.h"

@interface FilmView : NSView
@property(strong) NSBitmapImageRep *bitmap;
@end
@implementation FilmView
- (void)drawRect:(NSRect)dirty
{
    NSGraphicsContext.currentContext.imageInterpolation = NSImageInterpolationNone;
    [self.bitmap drawInRect:self.bounds];
}
@end

static NSWindow *window;
static FilmView *view;

void window_present(const unsigned char *rgb, int width, int height)
{
    @autoreleasepool {
        if (!window) {
            [NSApplication sharedApplication];
            [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
            [NSApp finishLaunching];
            NSRect area = NSMakeRect(0, 0, width, height);
            window = [[NSWindow alloc] initWithContentRect:area
                styleMask:NSWindowStyleMaskTitled | NSWindowStyleMaskClosable
                backing:NSBackingStoreBuffered defer:NO];
            window.releasedWhenClosed = NO;
            window.title = @"M-Film  •  PowerShot simulator";
            view = [[FilmView alloc] initWithFrame:area];
            view.bitmap = [[NSBitmapImageRep alloc] initWithBitmapDataPlanes:NULL
                pixelsWide:width pixelsHigh:height bitsPerSample:8 samplesPerPixel:3
                hasAlpha:NO isPlanar:NO colorSpaceName:NSDeviceRGBColorSpace bytesPerRow:width*3 bitsPerPixel:24];
            window.contentView = view;
            [window center];
            [window makeKeyAndOrderFront:nil];
            [NSApp activateIgnoringOtherApps:YES];
        }
        memcpy(view.bitmap.bitmapData, rgb, (size_t)width * height * 3);
        [view setNeedsDisplay:YES];
        [window displayIfNeeded];
    }
}

int window_closed(void) { return window && !window.visible; }

static int film_key(NSEvent *event)
{
    NSString *chars = event.charactersIgnoringModifiers.lowercaseString;
    if (chars.length != 1) return FK_NONE;
    switch ([chars characterAtIndex:0]) {
        case NSLeftArrowFunctionKey: return FK_LEFT;
        case NSRightArrowFunctionKey: return FK_RIGHT;
        case NSUpArrowFunctionKey: return FK_UP;
        case NSDownArrowFunctionKey: return FK_DOWN;
        case '[': return FK_WHEEL_L;
        case ']': return FK_WHEEL_R;
        case ',': return FK_DIAL_L;
        case '.': return FK_DIAL_R;
        case ' ': case '\r': return FK_SET;
        case 27: case 'm': return FK_MENU;
        case 'i': return FK_INFO;
        case 'p': return FK_PLAY;
        case 's': return 0x400; /* host shutter */
        case 'h': return FK_HOME;
        default: return FK_NONE;
    }
}

int window_key(void)
{
    @autoreleasepool {
        NSEvent *event;
        while ((event = [NSApp nextEventMatchingMask:NSEventMaskAny untilDate:nil
                              inMode:NSDefaultRunLoopMode dequeue:YES])) {
            if (event.type == NSEventTypeKeyDown || event.type == NSEventTypeKeyUp) {
                if ((event.modifierFlags & NSEventModifierFlagCommand) &&
                    [event.charactersIgnoringModifiers.lowercaseString isEqualToString:@"q"]) {
                    [window close];
                    return FK_NONE;
                }
                int key = film_key(event);
                if (key && event.type == NSEventTypeKeyUp && key >= FK_LEFT && key <= FK_DOWN)
                    return key | FK_RELEASE;
                if (key && event.type == NSEventTypeKeyDown && !event.isARepeat)
                    return key;
            } else {
                [NSApp sendEvent:event];
            }
        }
    }
    return FK_NONE;
}
