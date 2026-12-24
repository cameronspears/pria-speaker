#import <AppKit/AppKit.h>
#import <CoreImage/CoreImage.h>
#import <PDFKit/PDFKit.h>

// Verify the actual print page without writing a second copy of its QR.
static CIImage *pageImage(NSString *path, NSString *payload) {
    PDFDocument *doc=[[PDFDocument alloc] initWithURL:[NSURL fileURLWithPath:path]];
    if (doc.pageCount!=1 || doc.isEncrypted) return nil;
    PDFPage *page=[doc pageAtIndex:0];
    if (!page.string.length || [page.string containsString:payload]) return nil;
    NSSize size=[page boundsForBox:kPDFDisplayBoxMediaBox].size;
    if (size.width!=612 || size.height!=792) return nil;
    NSImage *thumb=[page thumbnailOfSize:NSMakeSize(1530,1980) forBox:kPDFDisplayBoxMediaBox];
    return [CIImage imageWithData:thumb.TIFFRepresentation];
}

int main(int argc,const char **argv) { @autoreleasepool {
    BOOL screen=argc==3 && !strcmp(argv[1],"--screen");
    BOOL verify=screen || (argc==3 && !strcmp(argv[1],"--verify"));
    if (!verify && argc!=2) return 2;
    NSString *path=[NSString stringWithUTF8String:argv[argc-1]];
    NSData *input=[[NSFileHandle fileHandleWithStandardInput] readDataToEndOfFile];
    NSString *value=[[NSString alloc] initWithData:input encoding:NSASCIIStringEncoding];
    if (!value.length) return 2;
    CIContext *context=[CIContext contextWithOptions:@{kCIContextUseSoftwareRenderer:@YES}];
    CIImage *img;
    NSData *png=nil;
    if (screen) {
        img=[CIImage imageWithContentsOfURL:[NSURL fileURLWithPath:path]];
    } else if (verify) {
        img=pageImage(path,value);
    } else {
        CIFilter *filter=[CIFilter filterWithName:@"CIQRCodeGenerator"];
        [filter setValue:input forKey:@"inputMessage"];
        [filter setValue:@"Q" forKey:@"inputCorrectionLevel"];
        CIImage *q=filter.outputImage;
        CIImage *bg=[[CIImage imageWithColor:[CIColor colorWithRed:1 green:1 blue:1]]
                     imageByCroppingToRect:CGRectInset(q.extent,-5,-5)];
        CIImage *scaled=[[q imageByCompositingOverImage:bg]
                        imageByApplyingTransform:CGAffineTransformMakeScale(16,16)];
        CGImageRef g=[context createCGImage:scaled fromRect:scaled.extent];
        if (!g) return 1;
        NSBitmapImageRep *bitmap=[[NSBitmapImageRep alloc] initWithCGImage:g];
        CGImageRelease(g);
        png=[bitmap representationUsingType:NSBitmapImageFileTypePNG properties:@{}];
        img=[CIImage imageWithData:png];
    }
    if (!img) return 1;
    CIDetector *reader=[CIDetector detectorOfType:CIDetectorTypeQRCode context:context
                                        options:@{CIDetectorAccuracy:CIDetectorAccuracyHigh}];
    NSArray *hits=[reader featuresInImage:img];
    if (hits.count!=1 || ![value isEqualToString:[hits.firstObject messageString]]) return 1;
    if (verify) return 0;
    return [png writeToFile:path options:NSDataWritingWithoutOverwriting error:NULL] ? 0 : 2;
}}
