import Foundation
import CoreImage
import AppKit
let bytes = FileHandle.standardInput.readDataToEndOfFile()
let qr = CIFilter(name:"CIQRCodeGenerator")!
qr.setValue(bytes,forKey:"inputMessage")
qr.setValue("M",forKey:"inputCorrectionLevel")
let small=qr.outputImage!
let white=CIImage(color: CIColor.white).cropped(to:small.extent.insetBy(dx:-4,dy:-4))
let output=small.composited(over:white).transformed(by:CGAffineTransform(scaleX:8,y:8))
let bitmap=NSBitmapImageRep(ciImage:output)
try bitmap.representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:CommandLine.arguments[1]))
