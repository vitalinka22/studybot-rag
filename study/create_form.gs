/**
 * StudyBot study - creates the participant form and its answer sheet in your Google account.
 *
 * How to run:
 *   1. script.google.com -> New project -> paste this file -> Save
 *   2. Choose the function "createStudyForm" at the top -> Run -> allow access
 *   3. View -> Logs (or "Execution log") shows the links to the form, the sheet and the participant links
 *
 * Based on the QU Lab "MTS Questionnaire" (demographics, UEQ, UEQ+, feedback), adapted to StudyBot,
 * plus consent, the fields for the simulated twin, BFI-10, interests and goals.
 */

const STUDYBOT_URL = 'https://studybot-tu.streamlit.app/';
const NUMBER_OF_PARTICIPANT_LINKS = 35;   // P00 (my own test) ... P34

function createStudyForm() {
  const form = FormApp.create('StudyBot study – participant form');
  form.setDescription(
    'Thank you for taking part in this study for my bachelor thesis at the Quality and Usability Lab, TU Berlin. ' +
    'Please read carefully and fill out this questionnaire all the way to the end. It takes about 30 minutes, including the chat.');
  form.setProgressBar(true);
  form.setCollectEmail(false);
  form.setAllowResponseEdits(false);
  form.setLimitOneResponsePerUser(false);

  // ---------- Section 1: welcome and consent ----------
  form.addSectionHeaderItem()
    .setTitle('Information about the study')
    .setHelpText(
      'In this study you will chat with StudyBot, a chatbot that answers questions about studying at TU Berlin, ' +
      'and answer some questions before and after the chat (about 30 minutes in total).\n\n' +
      'Participation is voluntary. You can stop at any time without giving a reason. We do not ask for your name. ' +
      'Your answers and the chat are stored under a participant number only, used for this bachelor thesis and analysed in anonymous form. ' +
      'Some of your answers (for example age, interests and your goals) are also used to create a simulated user (an AI "twin") ' +
      'that chats with StudyBot in the same way, for comparison.\n\n' +
      'The chat runs on a university AI service (GWDG Academic Cloud). Please do not enter personal data such as your name, ' +
      'address or student ID in the chat.\n\n' +
      'Contact: Vitalina Alipova (vitalinka.alipova2002@gmail.com), supervisor: Adnan Ahmad (adnan.ahmad@tu-berlin.de).');
  form.addCheckboxItem()
    .setTitle('Consent')
    .setChoiceValues(['I have read the information and agree to take part.'])
    .setRequired(true);
  const participantItem = form.addTextItem()
    .setTitle('Participant number')
    .setHelpText('Already filled in if you opened the link from your invitation (for example P07).')
    .setRequired(true);

  // ---------- Section 2: about you (QU Lab form, adapted) ----------
  form.addPageBreakItem().setTitle('About you');
  form.addTextItem()
    .setTitle('Age')
    .setValidation(FormApp.createTextValidation().requireNumberBetween(16, 99)
      .setHelpText('Please enter your age as a number.').build())
    .setRequired(true);
  multipleChoice(form, 'What gender identity do you identify with?',
    ['male', 'female', 'diverse', 'I prefer not to answer']);
  multipleChoice(form, 'Have you used a chatbot to look for information before (e.g. ChatGPT, a university or company chatbot)?',
    ['Yes', 'No']);
  scale(form, 'How would you rate your technical knowledge?', 1, 5, 'Very low', 'Very high');
  scale(form, 'How often do you use chatbots or voice assistants (e.g. ChatGPT, Siri, Alexa, Google Assistant)?',
    1, 5, 'Never', 'Every day');

  // ---------- Section 3: your situation (for the simulated twin) ----------
  form.addPageBreakItem().setTitle('Your situation')
    .setHelpText('These answers help us create your simulated twin.');
  form.addTextItem()
    .setTitle('What are you doing at the moment?')
    .setHelpText('For example: last year of school, bachelor in Biology, working as a software developer')
    .setRequired(true);
  multipleChoice(form, 'Which degree are you interested in?', ['Bachelor', 'Master', 'Not sure yet']);
  multipleChoice(form,
    'Where did you get your school-leaving certificate (for a bachelor) or your first degree (for a master)?',
    ['Germany', 'Another EU country', 'Outside the EU']);
  multipleChoice(form, 'How much do you know about studying in Germany?',
    ['Almost nothing', 'I have read a little on the TU Berlin website', 'I know the German university system well']);
  form.addMultipleChoiceItem()
    .setTitle('In which language would you like to chat with StudyBot?')
    .setChoiceValues(['English', 'German'])
    .showOtherOption(true)
    .setRequired(true);
  multipleChoice(form, 'How do you usually write in chats?',
    ['Formal (full sentences, polite)', 'Informal (short, casual)']);

  // ---------- Section 4: personality (BFI-10) ----------
  form.addPageBreakItem().setTitle('About your personality');
  form.addGridItem()
    .setTitle('I see myself as someone who …')
    .setRows([
      '… is reserved',
      '… is generally trusting',
      '… tends to be lazy',
      '… is relaxed, handles stress well',
      '… has few artistic interests',
      '… is outgoing, sociable',
      '… tends to find fault with others',
      '… does a thorough job',
      '… gets nervous easily',
      '… has an active imagination',
    ])
    .setColumns(['Disagree strongly', 'Disagree a little', 'Neither agree nor disagree', 'Agree a little', 'Agree strongly'])
    .setRequired(true);

  // ---------- Section 5: interests ----------
  form.addPageBreakItem().setTitle('Your interests');
  multipleChoice(form, 'Which describes you best?', [
    'I am interested in one specific study program',
    'I am undecided between a few study programs',
    "I don't have a study program in mind yet",
  ]);
  form.addTextItem()
    .setTitle('If you have study programs in mind, which ones?')
    .setHelpText('Optional');
  form.addParagraphTextItem()
    .setTitle('What are your general interests and hobbies?')
    .setHelpText('They do not need to match a study program.')
    .setRequired(true);

  // ---------- Section 6: goals ----------
  form.addPageBreakItem().setTitle('Your goals')
    .setHelpText('Imagine you are thinking about studying at TU Berlin. Before you start the chat, ' +
      'write down 2–3 things you would like to find out from StudyBot.');
  form.addTextItem().setTitle('Goal 1').setRequired(true);
  form.addTextItem().setTitle('Goal 2').setRequired(true);
  form.addTextItem().setTitle('Goal 3').setHelpText('Optional');

  // ---------- Section 7: chat ----------
  form.addPageBreakItem().setTitle('Chat with StudyBot')
    .setHelpText(
      'Now open StudyBot in a new browser tab with the link from your invitation (it contains your participant number) ' +
      'and enter the access code from your invitation.\n\n' +
      'Ask your questions in your own words and chat as long as you like. ' +
      'When you are done, come back to this tab and click "Next".');
  form.addCheckboxItem()
    .setTitle('Chat')
    .setChoiceValues(['I have finished chatting with StudyBot.'])
    .setRequired(true);

  // ---------- Section 8: goals after the chat ----------
  form.addPageBreakItem().setTitle('Your goals after the chat');
  const success = ['Fully', 'Partly', 'Not at all'];
  multipleChoice(form, 'Goal 1: did you find out what you wanted?', success);
  multipleChoice(form, 'Goal 2: did you find out what you wanted?', success);
  multipleChoice(form, 'Goal 3: did you find out what you wanted?', success.concat(['I had no goal 3']));
  form.addParagraphTextItem()
    .setTitle('Did you also ask about other things? If yes, what, and did you get an answer?')
    .setHelpText('Optional');

  // ---------- Section 9: UEQ (26 pairs, as in the QU Lab form) ----------
  form.addPageBreakItem().setTitle('UEQ')
    .setHelpText(
      'For the assessment of StudyBot, please fill out the following questionnaire. It consists of pairs of contrasting ' +
      'attributes that may apply to StudyBot. The circles between the attributes represent gradations between the opposites. ' +
      'Please tick the circle that most closely reflects your impression.\n\n' +
      'Please decide spontaneously. Don’t think too long about your decision to make sure that you convey your original impression. ' +
      'Please always check one answer, even if you are unsure about your assessment of a pair of terms or if you think that it does not fit. ' +
      'It is your personal opinion that counts. There is no wrong or right answer!');
  const ueq = [
    ['annoying', 'enjoyable'], ['not understandable', 'understandable'], ['creative', 'dull'],
    ['easy to learn', 'difficult to learn'], ['valuable', 'inferior'], ['boring', 'exciting'],
    ['not interesting', 'interesting'], ['unpredictable', 'predictable'], ['fast', 'slow'],
    ['inventive', 'conventional'], ['obstructive', 'supportive'], ['good', 'bad'],
    ['complicated', 'easy'], ['unlikable', 'pleasing'], ['usual', 'leading edge'],
    ['unpleasant', 'pleasant'], ['secure', 'not secure'], ['motivating', 'demotivating'],
    ['meets expectations', 'does not meet expectations'], ['inefficient', 'efficient'], ['clear', 'confusing'],
    ['impractical', 'practical'], ['organized', 'cluttered'], ['attractive', 'unattractive'],
    ['friendly', 'unfriendly'], ['conservative', 'innovative'],
  ];
  ueq.forEach(function (pair) {
    scale(form, pair[0] + ' – ' + pair[1], 1, 7, pair[0], pair[1]);
  });

  // ---------- Section 10: UEQ+ (7 scales, as in the QU Lab form) ----------
  form.addPageBreakItem().setTitle('UEQ+')
    .setHelpText('The next pages contain opposing pairs in groups relating to one aspect. Under each group, ' +
      'please also state how important this aspect is for your overall impression of StudyBot.');
  const ueqPlus = [
    ['Intuitive use', 'In my opinion, using StudyBot is …',
      [['difficult', 'easy'], ['illogical', 'logical'], ['not plausible', 'plausible'], ['inconclusive', 'conclusive']]],
    ['Trustworthiness of content', 'In my opinion, the information provided by StudyBot is …',
      [['useless', 'useful'], ['implausible', 'plausible'], ['untrustworthy', 'trustworthy'], ['inaccurate', 'accurate']]],
    ['Quality of content', 'In my opinion, the information provided by StudyBot is …',
      [['obsolete', 'up-to-date'], ['not interesting', 'interesting'], ['poorly prepared', 'well prepared'],
       ['incomprehensible', 'comprehensible']]],
    ['Clarity', 'In my opinion, the user interface of StudyBot looks …',
      [['poorly grouped', 'well grouped'], ['unstructured', 'structured'], ['disordered', 'ordered'],
       ['disorganized', 'organized']]],
    ['Response behavior', 'In my opinion, the response behavior of StudyBot is …',
      [['artificial', 'natural'], ['unpleasant', 'pleasant'], ['unlikeable', 'likeable'], ['boring', 'entertaining']]],
    ['Response quality', 'The answers given by StudyBot are …',
      [['inappropriate', 'suitable'], ['useless', 'useful'], ['not helpful', 'helpful'], ['unintelligent', 'intelligent']]],
    ['Comprehensibility', 'In my opinion, StudyBot has understood my questions …',
      [['complicated', 'simple'], ['ambiguous', 'unambiguous'], ['inaccurate', 'accurate'], ['enigmatic', 'explainable']]],
  ];
  ueqPlus.forEach(function (group) {
    const name = group[0], sentence = group[1], pairs = group[2];
    form.addPageBreakItem().setTitle(name).setHelpText(sentence);
    pairs.forEach(function (pair) {
      // the scale name in the title keeps the column names in the answer sheet unique
      scale(form, name + ': ' + pair[0] + ' – ' + pair[1], 1, 7, pair[0], pair[1]);
    });
    scale(form, 'How important is "' + name.toLowerCase() + '" for your overall impression of StudyBot?',
      1, 7, 'Completely irrelevant', 'Very important');
  });

  // ---------- Section 11: feedback ----------
  form.addPageBreakItem().setTitle('Feedback');
  form.addParagraphTextItem()
    .setTitle('Do you have any suggestions or comments for improving StudyBot?')
    .setHelpText('Optional');
  form.setConfirmationMessage(
    'Thank you very much for taking part! StudyBot’s answers come from the TU Berlin website, but it can make mistakes – ' +
    'for important decisions, please check the official TU Berlin pages or the Academic Advising Service.');

  // ---------- Answer sheet ----------
  const sheet = SpreadsheetApp.create('StudyBot study – participant answers');
  form.setDestination(FormApp.DestinationType.SPREADSHEET, sheet.getId());

  // ---------- Personal links: pre-filled form + StudyBot, one row per participant ----------
  const links = sheet.insertSheet('Participant links');
  links.appendRow(['Participant', 'Form link (number pre-filled)', 'StudyBot link']);
  for (let number = 0; number < NUMBER_OF_PARTICIPANT_LINKS; number++) {
    const id = 'P' + String(number).padStart(2, '0');
    const formLink = form.createResponse()
      .withItemResponse(participantItem.createResponse(id))
      .toPrefilledUrl();
    links.appendRow([id, formLink, STUDYBOT_URL + '?participant=' + id]);
  }
  links.autoResizeColumn(1);

  Logger.log('Edit the form:    ' + form.getEditUrl());
  Logger.log('Public form link: ' + form.getPublishedUrl());
  Logger.log('Answer sheet:     ' + sheet.getUrl() + '  (tab "Participant links" has the personal links)');
}

/** A required multiple-choice question. */
function multipleChoice(form, title, choices) {
  return form.addMultipleChoiceItem().setTitle(title).setChoiceValues(choices).setRequired(true);
}

/** A required linear scale, e.g. 1-5 or 1-7, with labels at both ends. */
function scale(form, title, low, high, lowLabel, highLabel) {
  return form.addScaleItem().setTitle(title).setBounds(low, high).setLabels(lowLabel, highLabel).setRequired(true);
}
