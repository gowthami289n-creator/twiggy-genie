import Foundation
import FoundationModels

struct FindFood: Tool {
    let name = "findFood"
    let description = "Find a suitable dish by a short, common English dish name or cuisine."
    typealias Arguments = GeneratedContent
    let choices: [String]
    var parameters: GenerationSchema { GenerationSchema(type: GeneratedContent.self, properties: [
        .init(name:"phrase",description:"English dish or cuisine name only",type:String.self, guides:[.anyOf(choices)])
    ]) }
    func call(arguments: Arguments) async throws -> String {
        let phrase = try arguments.value(String.self, forProperty: "phrase")
        // The host executes the first tool request. No generated follow-up text is trusted.
        FileHandle.standardOutput.write(Data(phrase.utf8))
        exit(0)
    }
}

@main struct GenieModel {
    static func main() async throws {
        guard SystemLanguageModel.default.availability == .available, let request = readLine(), let names = readLine() else {exit(1)}
        let session = LanguageModelSession(tools: [FindFood(choices:names.components(separatedBy:", "))], instructions: """
        You interpret Indian food requests. Call findFood once for a dish, cuisine or craving, even if indirect. For ambiguous or unrelated requests, ask a question instead. Never issue checkout commands. For the phrase argument choose exactly one item from this list of allowed search terms: \(names).
        """)
        _ = try? await session.respond(to:request, options: GenerationOptions(sampling:.greedy, maximumResponseTokens: 128))
        
    }
}
